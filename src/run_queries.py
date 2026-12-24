import duckdb
import pandas as pd
from pathlib import Path


base_dir = Path(__file__).resolve().parent.parent

sql_dir = base_dir / "sql"
reports_dir = base_dir / "reports"
processed_dir = base_dir / "data" / "processed"
raw_dir = base_dir / "data" / "raw"


business_questions = {

    1: "How many delivered orders are there after cleaning across all 16 weeks?",

    2: "What is the net GMV by city since launch, ranked?",

    3: "What percentage of orders since launch are night orders?",

    4: "What is the average order value of night and day orders since launch?",

    5: "What is the on-time delivery percentage for night and day orders since launch?",

    6: "What is the contribution margin per night and day order since launch, including empty store-nights?",

    7: "Which city has the most negative contribution margin per night order?",

    8: "What percentage of night customers placed two or more night orders since launch?",

    9: "What is refunded GMV as a percentage of GMV for night and day orders since launch?",

    10: "How many duplicate order rows were removed?",

    11: "How many raw rows contain UTC timestamps?",

    12: "What are night orders per assigned user in the free-delivery and control groups since launch, and the percentage lift?"

}

def create_connection():

    connection = duckdb.connect(database=":memory:")

    orders_path = (
        processed_dir / "cleaned_orders.parquet"
    ).as_posix()

    raw_orders_path = (
        raw_dir / "orders.csv"
    ).as_posix()

    experiment_path = (
        raw_dir / "experiment_assignment.csv"
    ).as_posix()

    stores_path = (
        raw_dir / "stores.csv"
    ).as_posix()

    rider_path = (
        raw_dir / "cost_rider_by_hour.csv"
    ).as_posix()

    cost_path = (
        raw_dir / "cost_sheet.json"
    ).as_posix()

    connection.execute(f"""
        CREATE VIEW orders AS
        SELECT *
        FROM read_parquet('{orders_path}')
    """)

    connection.execute(f"""
        CREATE VIEW raw_orders AS
        SELECT *
        FROM read_csv_auto(
            '{raw_orders_path}',
            all_varchar = true
        )
    """)

    connection.execute(f"""
        CREATE VIEW experiment AS
        SELECT *
        FROM read_csv_auto('{experiment_path}')
    """)

    connection.execute(f"""
        CREATE VIEW stores AS
        SELECT *
        FROM read_csv_auto('{stores_path}')
    """)

    connection.execute(f"""
        CREATE VIEW rider_rates AS
        SELECT *
        FROM read_csv_auto('{rider_path}')
    """)

    connection.execute(f"""
        CREATE VIEW costs AS
        SELECT *
        FROM read_json_auto('{cost_path}')
    """)

    margin_view_path = sql_dir / "create_margin_view.sql"

    with open(margin_view_path, "r", encoding="utf-8") as file:
        margin_query = file.read()

    connection.execute(margin_query)

    return connection


def run_query(connection, file_name):

    file_path = sql_dir / file_name

    with open(file_path, "r", encoding="utf-8") as file:
        query = file.read()

    result = connection.execute(query).df()

    return result, query


def format_answer(question_id, result):

    if result.empty:
        raise ValueError(f"No result for question {question_id}")

    row = result.iloc[0]

    if question_id == 1:

        return f"{int(row['total_delivered_orders']):,} delivered orders"

    elif question_id == 2:

        answers = []

        for city in result.itertuples(index=False):

            answers.append(
                f"{city.city_rank}. {city.city} - INR {city.net_gmv:,.2f}"
            )

        return " | ".join(answers)

    elif question_id == 3:

        return f"{row['night_order_share_pct']:.2f}%"

    elif question_id == 4:

        answers = []

        for item in result.itertuples(index=False):

            answers.append(
                f"{item.hour_band} - INR {item.average_order_value:,.2f}"
            )

        return " | ".join(answers)

    elif question_id == 5:

        answers = []

        for item in result.itertuples(index=False):

            answers.append(
                f"{item.hour_band} - {item.on_time_pct:.2f}%"
            )

        return " | ".join(answers)

    elif question_id == 6:

        answers = []

        for item in result.itertuples(index=False):

            answers.append(
                f"{item.hour_band} - INR {item.cm_per_order:,.2f}"
            )

        return " | ".join(answers)

    elif question_id == 7:

        return (
            f"{row['city']} - INR "
            f"{row['cm_per_night_order']:,.2f} per night order"
        )

    elif question_id == 8:

        return f"{row['night_repeat_rate_pct']:.2f}%"

    elif question_id == 9:

        answers = []

        for item in result.itertuples(index=False):

            answers.append(
                f"{item.hour_band} - {item.refund_rate_pct:.2f}%"
            )

        return " | ".join(answers)

    elif question_id == 10:

        return f"{int(row['duplicate_rows_removed']):,} rows"

    elif question_id == 11:

        return f"{int(row['raw_utc_rows']):,} rows"

    elif question_id == 12:

        return (
            f"Free delivery - {row['free_delivery_orders_per_user']:.6f} | "
            f"Control - {row['control_orders_per_user']:.6f} | "
            f"Lift - {row['lift_pct']:.2f}%"
        )

    else:

        raise ValueError("Invalid question ID")

def get_complete_query(question_id, query):

    if question_id in [6, 7]:

        view_path = sql_dir / "create_margin_view.sql"

        with open(view_path, "r", encoding="utf-8") as file:

            view_query = file.read()

        return view_query.strip() + "\n\n" + query.strip()

    return query.strip()


def main():

    connection = create_connection()

    queries = [
        "q01_delivered_orders.sql",
        "q02_city_net_gmv.sql",
        "q03_night_order_share.sql",
        "q04_average_order_value.sql",
        "q05_on_time_delivery.sql",
        "q06_contribution_margin.sql",
        "q07_worst_city.sql",
        "q08_night_repeat_rate.sql",
        "q09_refund_rate.sql",
        "q10_duplicate_orders.sql",
        "q11_utc_timestamps.sql",
        "q12_experiment_lift.sql"
    ]

    answers = []

    try:

        for file_name in queries:

            question_id = int(file_name[1:3])

            result, query = run_query(
                connection,
                file_name
            )

            print("\n", file_name)

            print(result.to_string(index=False))

            formatted_answer = format_answer(
                question_id,
                result
            )

            complete_query = get_complete_query(
                question_id,
                query
            )

            answers.append({
                "question_id": question_id,
                "business_question": business_questions[question_id],
                "answer": formatted_answer,
                "sql_query": complete_query,
                "sql_file": file_name
            })

        answer_table = pd.DataFrame(answers)

        if len(answer_table) != 12:
            raise ValueError("Expected exactly 12 answers")

        if not answer_table["question_id"].is_unique:
            raise ValueError("Duplicate question IDs found")

        if answer_table.isna().any().any():
            raise ValueError("Missing values in answer table")

        reports_dir.mkdir(parents=True, exist_ok=True)

        output_path = reports_dir / "answer_table.csv"

        answer_table.to_csv(
            output_path,
            index=False,
            encoding="utf-8-sig"
        )

        saved_answers = pd.read_csv(output_path)

        pd.testing.assert_frame_equal(
            answer_table,
            saved_answers,
            check_dtype=False
        )

        print("\nAnswer table generated successfully")

        print("Total questions:", len(answer_table))

        print("Output file:", output_path.name)

        print("\nFinal answers")

        print(
            answer_table[
                ["question_id", "answer"]
            ].to_string(index=False)
        )

    finally:

        connection.close()


if __name__ == "__main__":
    main()