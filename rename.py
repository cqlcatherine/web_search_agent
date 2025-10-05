import os
import re

folder = "/Users/q.chen/Work/Research/mas-benchmark/web_agent/reports_md_sonnet-4-9-26/"

pattern = re.compile(r".*_report_qid_(\w+)\.md$")
print(folder)
# for filename in os.listdir(folder):
#     print(filename)
#     match = pattern.match(filename)
#     print(match)
#     if match:
#         qid = match.group(1)
#         new_name = f"report_qid_{qid}_sd0.md"
#         old_path = os.path.join(folder, filename)
#         new_path = os.path.join(folder, new_name)
#         os.rename(old_path, new_path)
#         print(f"Renamed: {filename} -> {new_name}")

for filename in os.listdir(folder):
    if filename.endswith("_sdO.md"):
        # remove leading digits and underscore
        parts = filename.split("_", 1)
        if len(parts) == 2:
            new_name = parts[1].replace("_sdO.md", "_sd0.md")
            old_path = os.path.join(folder, filename)
            new_path = os.path.join(folder, new_name)
            os.rename(old_path, new_path)
            print(f"Renamed: {filename} -> {new_name}")