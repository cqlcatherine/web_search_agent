import pandas as pd
import argparse
from agent import run_agent
import os 

# def append_to_excel(path, new_df, sheet_name="processed_queries"):
#     """
#     Append rows to an existing Excel sheet (or create if not exists).
#     """
#     try:
#         # Load existing sheet
#         existing_df = pd.read_excel(path, sheet_name=sheet_name)
#         updated_df = pd.concat([existing_df, new_df], ignore_index=True)
#     except (FileNotFoundError, ValueError):
#         # File or sheet doesn’t exist → just use new_df
#         updated_df = new_df

#     # Write back (replace only this sheet)
#     with pd.ExcelWriter(path, mode="a", if_sheet_exists="replace", engine="openpyxl") as writer:
#         updated_df.to_excel(writer, sheet_name=sheet_name, index=False)

def save_report_markdown(report_text: str, idx: int, qid: str, output_dir: str = "reports_md"):
    """Save the raw report text to <idx>_<qid>.md"""
    import os
    os.makedirs(output_dir, exist_ok=True)
    filename = os.path.join(output_dir, f"{idx}_report_qid_{qid}_sdO.md")
    with open(filename, "w", encoding="utf-8") as f:
        f.write(report_text)   # ✅ just the report
    print(f"📝 Saved Markdown: {filename}")

def process_selected_queries(
    input_path: str,
    sheet_name: str,
    output_path: str,
    test_mode: bool = False,
    start_index: int = 0,
):
    """
    Process selected queries from an Excel file.
    """
    df = pd.read_excel(input_path, sheet_name=sheet_name)
    
        # Filter rows where Selected == 1
    if "Selected" not in df.columns:
        raise KeyError(f"'Selected' column not found in {sheet_name}")
    selected_df = df[df["Selected"] == 1].copy().reset_index(drop=True)


    if (selected_df.empty):
        print("No selected queries found")
        return

    if test_mode:
        if start_index < len(selected_df):
            row = selected_df.iloc[start_index]
            q, qid = row["Query"], str(row["qid"])
            print(f"⚠️ Test mode: Running only one query at index {start_index}, QID={qid}")
            result = run_agent(q)
            full_report = result.get("full_report")
            if full_report and not full_report.strip().startswith("{\"search\""):
                save_report_markdown(full_report, idx=start_index, qid=qid, output_dir=output_path)
            else:
                print(f"⚠️ Skipped saving, got search JSON instead of report for query {qid}")
            print("✅ Processed 1 query.")
        else:
            print(f"❌ start_index {start_index} out of range (0–{len(selected_df)-1})")
        return

    for idx in range(start_index, len(selected_df)):
        q = selected_df.loc[idx, "Query"]
        qid = str(selected_df.loc[idx, "qid"])
        print(f"Running agent for query {idx+1}/{len(selected_df)}: {q}")

        result = run_agent(q)
        full_report = result.get("full_report")

        if full_report and not full_report.strip().startswith("{\"search\""):
            save_report_markdown(full_report, idx=idx, qid=qid, output_dir=output_path)
        else:
            print(f"⚠️ Skipped saving, got search JSON instead of report for query {qid}")
        # result = run_agent(q)
        # full_report = result.get("full_report")
        # selected_df.loc[idx, "report"] = full_report

        # batch_results.append(selected_df.loc[idx, ["Query", "report"]])

        # # Periodically flush results to Excel
        # if (idx + 1) % save_every == 0 or idx == len(selected_df) - 1:
        #     batch_df = pd.DataFrame(batch_results)
        #     append_to_excel(output_path, batch_df, sheet_name="processed_queries")
        #     print(f"💾 Progress saved after {idx+1} queries → {output_path}")
        #     batch_results = []  # reset buffer
    
    print(f"✅ Processed {len(selected_df) - start_index} queries. Markdown files saved in {output_path}")


    # reports = []
    # for q in selected_df["Query"]:
    #     print(f"Running agent for query: {q}")
    #     result = run_agent(q)

    #     full_report = result["full_report"]
    #     if full_report is None:
    #         print(f"No report found for query: {q}")
    #         continue

    #     reports.append(result["full_report"])

    # selected_df["report"] = reports

    # selected_df.to_excel(output_path, sheet_name="processed_queries", index=False)
    # print(f"✅ Processed {len(selected_df)} queries. Results saved to {output_path}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Process queries from Excel with Claude+Tavily")
    parser.add_argument("--input", default="data/internal_verify_edr_benchmark_finalized.xlsx", help="Path to the input Excel file")
    parser.add_argument("--sheet", default="combined_new_0905", help="Sheet name to read")
    parser.add_argument("--output", default="reports_md_opus-4-1-9-29", help="Path to save the output Excel")
    parser.add_argument("--test", action="store_true", help="Run in test mode (process only 1 query)")
    parser.add_argument("--idx", type=int, default=0,
                        help="Start index for queries (default=0)")
    args = parser.parse_args()

    process_selected_queries(
        input_path=args.input,
        sheet_name=args.sheet,
        output_path=args.output,
        test_mode=args.test,
        start_index=args.idx
    )