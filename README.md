# Self-Verifying Bug Fixer

An AI team that fixes bugs in Python projects and checks its own work by running the code
in Docker. It was tested on real GitHub bugs, against a strong single AI, with hidden tests.

**Main result:** on 8 new real bugs the team solved 4 and the single AI solved 3. That is one
bug apart, so it does not show that the team is better. The team cost about 2.5 times as much.

## How it works

```mermaid
flowchart TD
    A[Bug report + project] --> B[Locator: which files matter?]
    B --> C[Coder: writes a small edit]
    B --> D[Tester: writes a test that must fail on the old code]
    C --> E[Docker: run the new test and the related old tests]
    D --> E
    E -->|an old test broke, or the new test still fails| F[Coder: sees the failure and tries again, up to 3 attempts]
    F --> E
    E -->|all checks passed| G[Fix is returned]
    E -->|no safe fix| H[A human is asked]
```

- The AI writes edits and tests. Plain Python code decides whether the checks passed.
- It runs the old tests that belong to the changed files. A fix that breaks one of them is never returned.
- If the new test never passes, a fix that broke nothing can still be returned, with a note.
- The code runs in Docker without internet access.

## Results on real bugs

The bugs come from [SWE-bench Verified](https://huggingface.co/datasets/SWE-bench/SWE-bench_Verified):
real bugs from projects such as scikit-learn, matplotlib and pytest. A fix is "solved" only if
it passes the hidden tests of the real fix and breaks none of the listed old tests.
Model: `gpt-oss-120b`.

### Fair test: 10 new bugs, one run

| | Solved | AI calls | Cost |
|---|---|---|---|
| Smart single AI | 3 of 8 | 10 | $0.0036 |
| **Lean team** (this project's main version) | **4 of 8** | 27 | $0.0088 |
| Searching team | 3 of 8 | 67 | $0.0317 |

- The bugs were picked by fixed rules, and the code was saved in Git before the run.
- Two of the 10 bugs were left out for all three systems, because even the real fix could not
  be marked as solved on the test machine.
- Calls and cost leave out finding the files, which was done once and shared by all three.

### Earlier test: 10 other bugs

| | Solved |
|---|---|
| Smart single AI | 5 of 10 |
| Lean team | 5 of 10 |

### What the searching team showed

The searching team was improved on those 10 earlier bugs and reached **7 of 10** there. On new
bugs it solved only **3 of 8**. The 7 was overfitting, and it is why the fair test was made.

## Results on small projects

28 questions on two small projects written for this work. Some reports are wrong on purpose,
and the right answer is then to refuse.

| | Right answers |
|---|---|
| Smart single AI | 26 of 28 (in both runs) |
| First team, with many agents | 21 of 28 |
| Lean team | 27 of 28 |

The lean team was built after these questions were known, so its 27 is not a fair score.

## What I learned

1. **A strong baseline matters.** The first team beat a simple AI, but one better prompt was as good as the team.
2. **More agents can make it worse.** The first team blocked correct fixes. Code checks replaced most of the agents.
3. **Practice scores mislead.** 7 of 10 became 3 of 8 on new bugs.
4. **Check the marking too.** A wrong test setting once marked correct fixes as wrong. Since then, the real fix must pass before any AI fix is marked.

[notes.md](notes.md) has the full list of problems and how each one was solved.

## Run it

You need Python 3.12 or newer, Docker, and an [OpenRouter](https://openrouter.ai) key.

```
pip install -r requirements.txt
docker build -t bugfixer-sandbox .
```

Copy `.env.example` to `.env` and add your key. Then:

| Command | What it does |
|---|---|
| `python main.py` | Small demo: the first team fixes one function |
| `python project_exam.py` | Shows the saved scores on the small projects |
| `python real_exam.py` | Shows the saved scores on the 10 earlier real bugs |
| `python fair_test.py score` | Shows the saved fair test results |

Finished answers are saved and not asked again. To repeat a test with new AI calls, move its
`results_...json` file away first (for the fair test, the files in `fair_answers`). Real bugs also download a large Docker image each.

The fair test runs on GitHub Actions, with one machine for each bug:
[fair-test.yml](.github/workflows/fair-test.yml).

## Limits

- 8 bugs are too few to say which system is better. On one bug the team won only because the AI gave it a different first answer.
- Only Python, and only bugs rated as less than 15 minutes of work.
- These bugs are public, so the AI model may have seen some of the fixes in its training.
- One AI model was tested.
