"""
If running in a google colab enviornment must run the below as well.
!pip uninstall -y bson pymongo
!pip install pymongo

You will also need to upload the below files from the repo
ChatLogHelpers.py
LabelingHelpers.py
Models.py
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from bson import decode_file_iter
from matplotlib.ticker import PercentFormatter
from pathlib import Path
from ChatLogHelpers import *
from LabelingHelpers import *
import re

# Helper function to load in the data
def load_survey(dataDir , surveyNumber):
  labelFrames = []
  valueFrames = []
  questions = None
  gotQuestions = False
  p = Path(dataDir)
  for f in p.iterdir():
    if f.is_file() and "survey" + str(surveyNumber) in f.name:
      # Handle label csvs
      if "label" in  f.name:
        data = pd.read_csv(f.resolve())
        if not gotQuestions:
          gotQuestions = True
          questions = data.iloc[0]
        data = data.iloc[2:]

        if "4-30" in f.name:
          data["Experiment"] = "CCHU"
        else:
          data["Experiment"] = "FCHU"

        labelFrames.append(data)
        print(f"Loaded in labels data from file {f.name}")
      # Handle value csvs
      elif "values" in f.name:
        data = pd.read_csv(f.resolve())
        data = data.iloc[2:]
        valueFrames.append(pd.read_csv(f.resolve()))
        print(f"Loaded in values data from file {f.name}")
      # Handle unknowns
      else:
        print(f"unkown file {f.name} in data directory")

  if len(labelFrames) != len(valueFrames):
    raise Exception("Number of value and label files are not equal")

  labels = pd.concat(labelFrames,axis = 0)
  values = pd.concat(valueFrames,axis = 0)

  print(f"Finished loading data for survey {surveyNumber}\n")
  return (labels,values,questions)

# Load in the data
# CHANGE THESE LINES TO YOUR OWN FILEPATH
survey1Folder="/content/drive/MyDrive/AllFrozoneSave/OneDrive_1_12-19-2026 (Unzipped Files)/survey1"
survey2Folder="/content/drive/MyDrive/AllFrozoneSave/OneDrive_1_12-19-2026 (Unzipped Files)/survey2"
preData,preValues,preQuestions = load_survey(survey1Folder,1) # The pre-survey stuff both CCHU and FCHU
postData,postValues,postQuestions = load_survey(survey2Folder,2) # The post-survey stuff both CCHU and FCHU

# Graphing Helpers
plt.rcParams["figure.figsize"] = (28, 6)
experiments = ["FCHU", "CCHU"]
exp_colors = {"FCHU": "#1f77b4", "CCHU": "#ff7f0e"}
bar_alpha = 0.85

def prepare_post_frames(labels_df, values_df):
    df = labels_df.copy().reset_index(drop=True)
    vals = values_df.copy().reset_index(drop=True)

    if "Experiment" not in vals.columns and "Experiment" in df.columns:
        vals["Experiment"] = df["Experiment"]

    for frame in (df, vals):
        for col in list(frame.columns):
            if col.endswith(".C2"):
                base = col[:-3]
                if base in frame.columns:
                    frame[base] = frame[base].fillna(frame[col])
    return df, vals

def is_frobot_question(col, questions_series):
    q_text = str(questions_series.get(col, ""))
    return (
        col.endswith(".F")
        or "[Field-FName]" in q_text
        or bool(re.search(r"\bfrobot\b", q_text, flags=re.IGNORECASE))
    )

def format_title(col, questions_series, active_experiments):
    title = str(questions_series.get(col, col))
    for token, replacement in bot_replacements.items():
        title = title.replace(token, replacement)
    title = re.sub(r"\s+", " ", title).strip()
    return f"{title}"

def to_percentages(ct, denom_series=None):
    """Convert a count crosstab (index=category, columns=experiments) to % per experiment."""
    pct = ct.astype(float).copy()
    if denom_series is None:
        denom_series = pct.sum(axis=0)
    for exp in pct.columns:
        denom = (
            denom_series.get(exp, 0)
            if hasattr(denom_series, "get")
            else denom_series[exp]
        )
        pct[exp] = (pct[exp] / denom * 100.0) if denom else 0.0
    return pct

def plot_grouped_bar(
    ct,
    title,
    active_experiments=None,
    rotate_xticks=0,
    as_percent=True,
    denom=None,
):
    cols = list(active_experiments) if active_experiments is not None else list(ct.columns)
    data_ct = ct.reindex(columns=cols, fill_value=0)
    plot_ct = to_percentages(data_ct, denom) if as_percent else data_ct.astype(float)

    x = np.arange(len(plot_ct))
    n_exp = len(cols)
    bar_width = 0.38 if n_exp > 1 else 0.55
    offsets = [-bar_width / 2, bar_width / 2] if n_exp == 2 else [0.0] * n_exp

    for exp, offset in zip(cols, offsets):
        plt.bar(
            x=x + offset,
            height=plot_ct[exp].values,
            width=bar_width,
            color=exp_colors.get(exp, "#5B84B1"),
            alpha=bar_alpha,
            label=exp,
        )

    plt.xticks(x, plot_ct.index, rotation=rotate_xticks)
    if as_percent:
        plt.ylabel("Percentage (%)")
        upper = max(100.0, float(plot_ct.values.max()) * 1.1) if plot_ct.size else 100.0
        plt.ylim(0, upper)
    else:
        plt.ylabel("Count")

    plt.title(title)
    if n_exp > 1:
        plt.legend(title="Experiment")
    plt.tight_layout()
    plt.show()
    plt.close()

def plot_grouped_barh(
    ct,
    title,
    xlabel=None,
    active_experiments=None,
    as_percent=True,
    denom=None,
):
    cols = list(active_experiments) if active_experiments is not None else list(ct.columns)
    data_ct = ct.reindex(columns=cols, fill_value=0)
    plot_ct = to_percentages(data_ct, denom) if as_percent else data_ct.astype(float)

    y = np.arange(len(plot_ct))
    n_exp = len(cols)
    bar_height = 0.38 if n_exp > 1 else 0.55
    offsets = [-bar_height / 2, bar_height / 2] if n_exp == 2 else [0.0] * n_exp

    for exp, offset in zip(cols, offsets):
        plt.barh(
            y=y + offset,
            width=plot_ct[exp].values,
            height=bar_height,
            color=exp_colors.get(exp, "#5B84B1"),
            alpha=bar_alpha,
            label=exp,
        )

    plt.yticks(y, plot_ct.index)
    if as_percent:
        plt.xlabel(xlabel or "Percentage (%)")
        upper = max(100.0, float(plot_ct.values.max()) * 1.1) if plot_ct.size else 100.0
        plt.xlim(0, upper)
    else:
        plt.xlabel(xlabel or "Count")

    plt.title(title)
    if n_exp > 1:
        plt.legend(title="Experiment")
    plt.tight_layout()
    plt.show()
    plt.close()

def plot_pre_multiselect(col, title, rename_map=None):
    valid_rows = preData[["Experiment", col]].dropna(subset=[col]).copy()
    denom = valid_rows.groupby("Experiment").size().reindex(experiments, fill_value=0)

    exploded = valid_rows.assign(**{col: valid_rows[col].astype(str).str.split(",")}).explode(col)
    exploded[col] = exploded[col].str.strip()
    if rename_map is not None:
        exploded[col] = exploded[col].replace(rename_map)

    ct = pd.crosstab(exploded[col], exploded["Experiment"]).reindex(
        columns=experiments, fill_value=0
    )
    pct = to_percentages(ct, denom)
    ct = ct.loc[pct.sum(axis=1).sort_values().index]
    plot_grouped_barh(ct, title, active_experiments=experiments, as_percent=True, denom=denom)

def plot_pre_single(col, title, order=None):
    valid = preData[["Experiment", col]].dropna(subset=[col]).copy()
    valid[col] = valid[col].astype(str).str.strip()
    valid = valid[valid[col] != ""]
    denom = valid.groupby("Experiment").size().reindex(experiments, fill_value=0)

    ct = pd.crosstab(valid[col], valid["Experiment"]).reindex(
        columns=experiments, fill_value=0
    )
    if order is not None:
        ct = ct.reindex(index=order, fill_value=0)
    else:
        ct = ct.loc[ct.sum(axis=1).sort_values(ascending=False).index]

    plot_grouped_bar(ct, title, active_experiments=experiments, as_percent=True, denom=denom)

def clean_q23_label(col, questions_series):
    raw = str(questions_series.get(col, col))
    # Pull the trailing topic after " - " if present
    if " - " in raw:
        return raw.rsplit(" - ", 1)[-1].strip()
    return re.sub(r"\s+", " ", raw).strip()

def prepare_q23_frame(values_df, labels_df):
    vals = values_df.copy().reset_index(drop=True)
    # Drop Qualtrics metadata rows if still present in postValues
    if "ResponseId" in vals.columns:
        vals = vals[vals["ResponseId"].astype(str).str.startswith("R_")].copy()

    if "Experiment" not in vals.columns and "Experiment" in labels_df.columns:
        lbl = labels_df.reset_index(drop=True)
        if "ResponseId" in vals.columns and "ResponseId" in lbl.columns:
            exp_map = lbl.set_index("ResponseId")["Experiment"]
            vals["Experiment"] = vals["ResponseId"].map(exp_map)
        else:
            vals["Experiment"] = lbl["Experiment"].iloc[: len(vals)].values

    for col in q23_cols:
        vals[col] = pd.to_numeric(vals[col], errors="coerce")
    return vals

def plot_q23_dumbbell(vals_df, questions_series, show_iqr=True):
    labels = [clean_q23_label(c, questions_series) for c in q23_cols]

    summary = []
    for col, label in zip(q23_cols, labels):
        row = {"col": col, "topic": label}
        for exp in experiments:
            s = vals_df.loc[vals_df["Experiment"] == exp, col].dropna()
            row[f"{exp}_mean"] = s.mean() if len(s) else np.nan
            row[f"{exp}_q25"] = s.quantile(0.25) if len(s) else np.nan
            row[f"{exp}_q75"] = s.quantile(0.75) if len(s) else np.nan
        summary.append(row)

    df_sum = pd.DataFrame(summary)
    # Sort by overall average rank (most important at top after invert_yaxis)
    df_sum["overall_mean"] = df_sum[["FCHU_mean", "CCHU_mean"]].mean(axis=1)
    df_sum = df_sum.sort_values("overall_mean", ascending=False).reset_index(drop=True)

    y = np.arange(len(df_sum))
    offsets = {"FCHU": -0.14, "CCHU": 0.14}

    fig, ax = plt.subplots(figsize=(22, 7.5))

    # Connector line between experiment means
    for i, r in df_sum.iterrows():
        if pd.notna(r["FCHU_mean"]) and pd.notna(r["CCHU_mean"]):
            ax.plot(
                [r["FCHU_mean"], r["CCHU_mean"]],
                [i, i],
                color="#9AA5B1",
                linewidth=2.0,
                zorder=1,
            )

    for exp in experiments:
        means = df_sum[f"{exp}_mean"].values
        y_pos = y + offsets[exp]

        if show_iqr:
            q25 = df_sum[f"{exp}_q25"].values
            q75 = df_sum[f"{exp}_q75"].values
            ax.hlines(
                y=y_pos,
                xmin=q25,
                xmax=q75,
                color=exp_colors[exp],
                linewidth=3.0,
                zorder=2,
            )

        ax.scatter(
            means,
            y_pos,
            s=130,
            color=exp_colors[exp],
            alpha=bar_alpha,
            edgecolors="white",
            linewidth=0.8,
            label=f"{exp} (mean{' + IQR' if show_iqr else ''})",
            zorder=3,
        )

    ax.set_yticks(y)
    ax.set_yticklabels(df_sum["topic"])
    ax.invert_yaxis()  # Top-ranked (lowest number) topic at the top
    ax.invert_xaxis()  # 1 (most important) on the left, 12 on the right
    ax.set_xticks(range(1, 13))
    ax.set_xlim(12.6, 0.4)
    ax.set_xlabel("Rank (1 = most important, 12 = least important)")
    ax.set_title("Topic importance rankings by experiment")
    ax.grid(axis="x", linestyle="--", alpha=0.35)
    ax.legend(title="Experiment", loc="lower right")

    plt.tight_layout()
    plt.show()
    plt.close()

likert_order = [
    "Strongly disagree",
    "Somewhat disagree",
    "Disagree",
    "Neutral",
    "Neither agree nor disagree",
    "Somewhat agree",
    "Agree",
    "Strongly agree",
]

bot_replacements = {
    "[Field-CName]": "coolbot",
    "[Field-FName]": "frobot",
    "[Field-HName]": "hotbot",
    "[Field-DName]": "bot",
}

label_map = {
    "To stay in touch with friends or family": "Friends/Family",
    "To follow news or current events": "News",
    "To learn about specific topics or hobbies": "Learning/Hobbies",
    "For entertainment": "Entertainment",
    "To post about your personal life or opinions": "Posting",
    "To participate in discussions or debates": "Debates",
    "To follow celebrities, influencers, or public figures": "Creators/Public figs",
    "I don't use social media": "Non-user",
}

order = [
    "Strongly disagree",
    "Disagree",
    "Neutral",
    "Agree",
    "Strongly agree",
]

plt.rcParams["figure.figsize"] = (22, 6)

plot_pre_multiselect("QSM01", "Which social media platforms do you use? (multi-select)")

label_map = {
    "To stay in touch with friends or family": "Friends/Family",
    "To follow news or current events": "News",
    "To learn about specific topics or hobbies": "Learning/Hobbies",
    "For entertainment": "Entertainment",
    "To post about your personal life or opinions": "Posting",
    "To participate in discussions or debates": "Debates",
    "To follow celebrities, influencers, or public figures": "Creators/Public figs",
    "I don't use social media": "Non-user",
}
plot_pre_multiselect(
    "QSM06",
    "Main reasons for using social media? (multi-select)",
    rename_map=label_map,
)

plot_pre_single("QSM02", "How often do you post or respond on social media?")
plot_pre_single("QSM03", "How often do you view content on social media without responding?")

likert_5_order = [
    "Strongly disagree",
    "Disagree",
    "Neutral",
    "Agree",
    "Strongly agree",
]
plot_pre_single(
    "QSM08",
    "I feel comfortable being close friends with someone who holds very different political beliefs from me.",
    order=likert_5_order,
)
plot_pre_single(
    "QSM09",
    "I use social media to consume news about political topics.",
    order=likert_5_order,
)
plot_pre_single(
    "QSM10",
    "I frequently encounter political discussion online (whether or not I participate).",
    order=likert_5_order,
)
plot_pre_single(
    "QSM12",
    "I feel safe expressing my opinions on social media.",
    order=likert_5_order,
)

# Post-survey analysis

# CHANGE THESE LINES TO YOUR OWN FILEPATH
logsCCHU="/content/drive/MyDrive/AllFrozoneSave/OneDrive_1_12-19-2026 (Unzipped Files)/chatlogs/chatrooms_4-30.bson"
logsFCHU="/content/drive/MyDrive/AllFrozoneSave/OneDrive_1_12-19-2026 (Unzipped Files)/chatlogs/chatrooms_4-14.bson"
logsPilot="/content/drive/MyDrive/AllFrozoneSave/OneDrive_1_12-19-2026 (Unzipped Files)/chatlogs/chatrooms_pilot_data.bson"

all_docs = {}
set_ids = []

with open(logsCCHU, "rb") as f:
    for doc in decode_file_iter(f):
      doc["Experiment"] = "CCHU"
      if doc["user_id"] in all_docs.keys():
        all_docs[doc["user_id"]].append(doc)
      else:
        all_docs[doc["user_id"]] = [doc]
      set_ids.append(doc["user_id"])

with open(logsFCHU, "rb") as f:
    for doc in decode_file_iter(f):
      doc["Experiment"] = "FCHU"
      if doc["user_id"] in all_docs.keys():
        all_docs[doc["user_id"]].append(doc)
      else:
        all_docs[doc["user_id"]] = [doc]
      set_ids.append(doc["user_id"])

with open(logsPilot , "rb") as f:
    for doc in decode_file_iter(f):
      doc["Experiment"] = "FCHU"
      if doc["user_id"] in all_docs.keys():
        all_docs[doc["user_id"]].append(doc)
      else:
        all_docs[doc["user_id"]] = [doc]
      set_ids.append(doc["user_id"])

set_ids = set([v for v in set(set_ids) if v not in ["lllllllllllllllllllllllla",'aaaaaaaaaaaaaaaaaaaaaaaa','llllllllllllllllllllllll','12']])
set_ids = list(set_ids)

topic_counts = {}

for id in set_ids:
  doc = all_docs[id][0]
  if doc["topic"] in topic_counts.keys():
    if doc["Experiment"] in topic_counts[doc["topic"]].keys():  
      topic_counts[doc["topic"]][doc["Experiment"]] += 1
    else:
      topic_counts[doc["topic"]][doc["Experiment"]] = 1
  else:
    topic_counts[doc["topic"]] = {}
    topic_counts[doc["topic"]][doc["Experiment"]] = 1
    
plotMe = pd.DataFrame.from_dict(topic_counts,orient="index")
ct_topics = (
    plotMe.reindex(columns=experiments, fill_value=0)
    .loc[lambda df: df.sum(axis=1).sort_values().index]
)

plot_grouped_barh(ct_topics, "Discussion topics by experiment", xlabel="Count")

post_df, post_vals = prepare_post_frames(postData, postValues)

all_cols = list(post_df.columns)
start_idx = all_cols.index("ZR01")
end_idx = all_cols.index("Q27") + 1
target_cols = [
    c
    for c in all_cols[start_idx:end_idx]
    if not c.startswith(("ZE.", "ZEb.", "Attention", "Q23_"))
    and c not in {"QE.ANY", "ZP02_4_TEXT", "Q27_8_TEXT"}
]

for col in target_cols:
    frobot_only = is_frobot_question(col, postQuestions)
    active_experiments = ["FCHU"] if frobot_only else experiments
    sub_df = post_df[post_df["Experiment"].isin(active_experiments)]
    title = format_title(col, postQuestions, active_experiments)

    if col == "Q27":
        exploded = sub_df[["Experiment", col]].dropna(subset=[col]).copy()
        exploded[col] = exploded[col].astype(str).str.split(",")
        exploded = exploded.explode(col)
        exploded[col] = exploded[col].str.strip()
        exploded = exploded[exploded[col] != ""]
        if exploded.empty:
            continue

        ct = pd.crosstab(exploded[col], exploded["Experiment"]).reindex(
            columns=active_experiments, fill_value=0
        )
        pct_ct = to_percentages(ct, denom_series=None)
        ct = ct.loc[pct_ct.sum(axis=1).sort_values().index]
        plot_grouped_barh(
            ct,
            title,
            xlabel="% of all selections",
            active_experiments=active_experiments,
            as_percent=True,
            denom=None,
        )
        continue

    valid = sub_df[["Experiment", col]].dropna(subset=[col]).copy()
    valid[col] = valid[col].astype(str).str.strip()
    valid = valid[valid[col] != ""]
    if valid.empty:
        continue

    denom = (
        valid.groupby("Experiment")
        .size()
        .reindex(active_experiments, fill_value=0)
    )
    ct = pd.crosstab(valid[col], valid["Experiment"]).reindex(
        columns=active_experiments, fill_value=0
    )

    present_likert = [o for o in likert_order if o in ct.index]
    if present_likert:
        extra = [idx for idx in ct.index if idx not in present_likert]
        ct = ct.reindex(present_likert + extra, fill_value=0)
    else:
        ct = ct.loc[ct.sum(axis=1).sort_values(ascending=False).index]

    plot_grouped_bar(
        ct,
        title,
        active_experiments=active_experiments,
        as_percent=True,
        denom=denom,
    )

q23_cols = [f"Q23_{i}" for i in range(1, 13)]
q23_vals = prepare_q23_frame(postValues, postData)
plot_q23_dumbbell(q23_vals, postQuestions, show_iqr=True)