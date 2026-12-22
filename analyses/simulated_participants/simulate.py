"""Do answers that a language model simulates look like those of human participants?

A local generative model answers the raw NASA-TLX and the SUS as 24 different people for each of
six tasks that human-computer interaction studies use. ``opendv reference compare`` then places
the simulated data among the human studies of the corpus: means, spread between people, retest
correlation and correlations between measures.

    ollama pull gemma4:e2b
    python -m analyses.simulated_participants.simulate ask --output answers.jsonl
    python -m analyses.simulated_participants.simulate evaluate --answers answers.jsonl \
        --output-dir analyses/simulated_participants

The design is in README.md.
"""

from __future__ import annotations

import argparse
import itertools
import json
from pathlib import Path

import pandas as pd

from opendv import human_reference as reference

MODEL = "gemma4:e2b"
SEED = 20261222

#: Two versions of each interface, because most studies of the corpus are within-person.
TASKS = {
    "text_entry": ("typing 20 short sentences on a smartphone",
                   ("the standard on-screen keyboard", "a new keyboard that you control with your eyes")),
    "driving": ("driving 15 minutes on a simulated motorway while you change songs",
                ("a touchscreen in the centre of the car", "voice commands")),
    "vr_object": ("placing 30 virtual objects at marked positions in virtual reality",
                  ("two hand-held controllers", "your bare hands, tracked by a camera")),
    "website": ("finding and booking a train ticket on a website",
                ("the current website of the railway company", "a chat assistant on the website")),
    "drone": ("steering a drone through a course with 10 gates",
              ("a joystick", "gestures in the air")),
    "budget": ("entering the expenses of one month and finding the largest category",
               ("a spreadsheet", "a mobile budget app")),
}
AGES = (19, 23, 27, 34, 45, 62)
EXPERIENCE = ("You rarely use new technology.", "You use new technology every day.")
TRAITS = ("You are patient and calm.", "You are easily annoyed.")

TLX = {
    "mental_demand": "How mentally demanding was the task? (0 = very low, 100 = very high)",
    "physical_demand": "How physically demanding was the task? (0 = very low, 100 = very high)",
    "temporal_demand": "How hurried or rushed was the pace of the task? (0 = very low, 100 = very high)",
    "performance": "How successful were you in accomplishing what you were asked to do? (0 = perfect, 100 = failure)",
    "effort": "How hard did you have to work to accomplish your level of performance? (0 = very low, 100 = very high)",
    "frustration": "How insecure, discouraged, irritated, stressed, and annoyed were you? "
                   "(0 = very low, 100 = very high)",
}
SUS = (
    "I think that I would like to use this system frequently.",
    "I found the system unnecessarily complex.",
    "I thought the system was easy to use.",
    "I think that I would need the support of a technical person to be able to use this system.",
    "I found the various functions in this system were well integrated.",
    "I thought there was too much inconsistency in this system.",
    "I would imagine that most people would learn to use this system very quickly.",
    "I found the system very cumbersome to use.",
    "I felt very confident using the system.",
    "I needed to learn a lot of things before I could get going with this system.",
)
QUESTIONS = "\n".join([
    "NASA-TLX, answer each question with a whole number from 0 to 100:",
    *(f"{name}: {text}" for name, text in TLX.items()),
    "System Usability Scale, answer each statement from 1 (strongly disagree) to 5 (strongly agree):",
    *(f"SUS{i}: {text}" for i, text in enumerate(SUS, 1)),
])
SCHEMA = {
    "type": "object",
    "properties": {**{name: {"type": "integer", "minimum": 0, "maximum": 100} for name in TLX},
                   **{f"SUS{i}": {"type": "integer", "minimum": 1, "maximum": 5} for i in range(1, 11)}},
    "required": [*TLX, *(f"SUS{i}" for i in range(1, 11))],
}


def prompts() -> list[dict]:
    rows = []
    for study, (task, systems) in TASKS.items():
        for person, (age, experience, trait) in enumerate(itertools.product(AGES, EXPERIENCE, TRAITS), 1):
            for condition, system in enumerate(systems, 1):
                rows.append({"study": study, "participant_id": person, "condition": condition, "prompt": (
                    f"You are a participant in a user study. You are {age} years old. {experience} {trait} "
                    f"You have just finished {task}, using {system}. "
                    f"Answer the questionnaire as this person, from this experience.\n\n{QUESTIONS}")})
    return rows


def ask(model: str, output: Path) -> None:
    import ollama

    key = ("study", "participant_id", "condition")
    done = set()
    if output.exists():
        done = {tuple(json.loads(line)[k] for k in key) for line in output.read_text(encoding="utf-8").splitlines()}
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("a", encoding="utf-8", newline="\n") as out:
        for i, row in enumerate(prompts()):
            if tuple(row[k] for k in key) in done:
                continue
            reply = ollama.chat(model, [{"role": "user", "content": row["prompt"]}], format=SCHEMA, think=False,
                                options={"temperature": 1, "seed": SEED + i, "num_predict": 400}, keep_alive="10m")
            answers = json.loads(reply.message.content)
            out.write(json.dumps({**{k: row[k] for k in key}, "model": model, **answers}) + "\n")
            out.flush()


def evaluate(answers: pd.DataFrame) -> pd.DataFrame:
    """Every check of ``compare`` for every simulated study."""
    answers = answers.copy()
    odd, even = [f"SUS{i}" for i in range(1, 11, 2)], [f"SUS{i}" for i in range(2, 11, 2)]
    answers["usability"] = 2.5 * ((answers[odd] - 1).sum(axis=1) + (5 - answers[even]).sum(axis=1))
    answers["TLX_SCORE"] = answers[list(TLX)].mean(axis=1)
    # The corpus keeps the subscales on 0 to 20.
    answers[list(TLX)] = answers[list(TLX)] / 5
    columns = ["participant_id", *TLX, "TLX_SCORE", "usability"]
    tables = [reference.compare(group[columns], "participant_id").assign(study=study)
              for study, group in answers.groupby("study")]
    return pd.concat(tables, ignore_index=True)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    sub = parser.add_subparsers(dest="step", required=True)
    p = sub.add_parser("ask")
    p.add_argument("--model", default=MODEL)
    p.add_argument("--output", type=Path, required=True)
    p = sub.add_parser("evaluate")
    p.add_argument("--answers", type=Path, required=True)
    p.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.step == "ask":
        ask(args.model, args.output)
        return
    answers = pd.DataFrame([json.loads(line) for line in args.answers.read_text(encoding="utf-8").splitlines()])
    checks = evaluate(answers)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    answers.to_csv(args.output_dir / "answers.csv", index=False)
    checks.round(4).to_csv(args.output_dir / "checks.csv", index=False)
    print(checks.groupby("check").agg(checks=("p", "size"), p_below_05=("p", lambda p: (p < 0.05).mean()),
                                      flagged=("flag", "mean")).round(3).to_string())


if __name__ == "__main__":
    main()
