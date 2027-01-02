## Problems and fixes

- Breaker wrote a wrong test: it expected count_vowels('café') == 2, although its
  own comment said é does not count. This made a correct fix look broken.
  Solution: added a Judge that decides whether the fix or the test is wrong.

- Judge gave different answers to the same question (ASK HUMAN, then REJECT) even
  at temperature 0. It happened only on the unclear case.
  Solution: ask 3 times; any disagreement goes to a human.

- A failed attack test did not show whether the fix was bad or the test was unfair.
  Solution: run the failed tests on the old code too. If they passed before,
  the fix broke something and is rejected without asking the Judge.
- My exam counted a harmless change (5 to 5.0) as a false fix. Added a separate
  "needless change" mark, which removed the single AI's only false fix.

- Hard exam, run 1: single AI and team tied (6 correct fixes, 1 false fix each).
  Both believed a wrong bug report (count_words).
- The Coder rewrote the function's description to match the wrong report, which
  then fooled the Breaker as well.
  Solution: a fix that changes the description is rejected.
- Added a Checker that compares the report with the description before work starts.
  On its first try it treated the code itself as a description.
  Solution: Python now reads the description, and the AI never sees the code.

- Hard exam, run 2 (with Checker): team 8/8, single AI 6/8. Not proof, because the
  Checker was written after seeing these questions.
- The Coder renamed an input (ranges -> rays) and every agent accepted it. That would
  break other code calling merge_ranges(ranges=...).
  Solution: a fix that changes the function's first line is rejected.

## Final exam (12 new questions, agents saved in Git before the run)

| Got right (of 12) | Run 1 | Run 2 |
|---|---|---|
| Simple single AI | 8 | 9 |
| Smart single AI (told to check the report) | - | 12 |
| Agent team | 11 | 10 |

- The simple AI made 3 false fixes in each run. The smart AI and the team made none.
- The smart AI beat the team with one call per question. On small functions, a better
  prompt was worth more than extra agents.
- The team held back 3 real bugs over the two runs. In run 2 both fixes were correct: once the
  Breaker imported a module that does not exist, once the Judge disagreed with itself.
  In run 1 (top_student) no fix was returned and the reason was not saved.
  Solution: if the Breaker's tests crash, it gets one more try.
- Judge voting left unchanged: one case is not enough reason to loosen a safety rule.
- The Checker stopped is_prime for a wrong reason in run 2. Right result, by luck.
- Limits: 12 small questions written by us, half of them wrong reports.

## Project exam 1 (library, 12 questions): smart AI 10, team 6

- The Checker blocked 6 real bugs. It mixed up "the system breaks a rule" (a bug) with
  "the report wants to break a rule" (a wrong report). The same sign was visible on
  is_prime before and was not fixed in time.
  Solution: the Checker now runs after the Tester and judges what the test expects.
- Tests with made-up AI replies cannot show that a prompt is unclear. Every new agent is
  now tried with the real AI on practice questions before an exam.
- The smart AI made its first false fix (it rewrote a description) and missed tie_order.
- Practice run of the new Checker with the real AI: 12 of 12 right on the library questions.
  Not proof, because these questions were already known.

## Project exam 2 (shop, 16 new questions)

Built after the Checker was moved. Team, prompts and questions are saved in Git before
the run and do not change until it ends.

## Real GitHub bugs (SWE-bench Verified, 10 picked by fixed rules)

- astropy-7166 first looked broken. Its pytest is from 2017 and ignores "-rA", so no passed
  test was listed by name. Solution: "-rfEp", checked with pytest 3.3.1 and 9.2.0.
- That change broke the marking of the two pytest bugs: their official answers also count
  names printed inside tests, which "-rfEp" hides. Both sides' fixes for pytest-7521 were the
  same line as the real fix and were still marked wrong. Noticed by reading the fixes.
  Solution: "-rAfEp" for the hidden tests, checked with six pytest versions, and the real
  fix must be marked as solved before any AI fix is marked. The saved fixes are marked
  again without new AI answers.

| Solved (of 10 real bugs) | |
|---|---|
| Smart single AI | 5 |
| Lean team | 5 |

- Both failed on two bugs because the file with the bug was never opened (matplotlib-24177,
  astropy-7166). The astropy report even names the broken class.
- The lean team lost pylint-6903 because its own test was wrong.
- Next version (real_plus.py): searches the project for names in the report without AI, keeps
  reading and searching before it fixes, and has clearer test instructions.
- These 10 bugs are practice from now on. The plan to stop after this exam was changed, so the
  new version has to prove itself on 10 new bugs, picked by the same rules, in one run.

- Practice run 1 of the searching team: 3 of 10, worse than the lean team (5). It solved
  astropy-7166 and pylint-6903, which it was built for, but lost four others.
  - pytest-7521, matplotlib-25311: the edit contained old lines that were copied slightly wrong
    or invented, and was refused three times. Now small copying mistakes are repaired, and
    for bigger ones the AI sees the real lines.
  - After a failed fix the AI got the last part of the output, which was a list of passed
    tests and not the failure. This also affected the lean team in the exam.
  - The search for names picked up normal words such as "line", "test" and "Python".
  - xarray-4094: wrong fix although its own test passed.
- Practice run 2, after these repairs: 7 of 10. It was tuned on these same bugs, so this is not a
  fair score.

## Fair test (10 new bugs, same rules, one run on GitHub Actions)

Code and bugs saved in Git before the run. Rule set before the run: the system that solves
the most becomes the main version, and nothing is changed afterwards.

| | Solved | AI calls | Cost |
|---|---|---|---|
| Smart single AI | 3 of 8 | 10 | $0.0036 |
| Lean team | 4 of 8 | 27 | $0.0088 |
| Searching team | 3 of 8 | 67 | $0.0317 |

- The lean team is the main version. One bug more is not proof that it is better.
- The searching team fell from 7 of 10 in practice to 3 of 8 on new bugs: overfitting.
- Left out for all three: scikit-learn-25232 and astropy-14309. The real fix was not marked as
  solved on GitHub's machine. The reason is not known yet.
- All three failed on the three matplotlib bugs (26208, 25479, 23476).
- scikit-learn-11310: the smart AI's edit was refused. The lean team's retry solved it.
- pytest-10081: the lean team's first answer was right and the smart AI's was wrong, for the same
  question. That is luck, not a result of the checks.
- pytest-7205: the lean team lost. It only changed how bytes are shown, the real fix changes all values.

## Agent team (started after the fair test)

- Reason: in the fair test every version wrote its fix without running anything first. Research on
  SWE-bench Verified shows that this AI model scores about 26% in a general setup and about 60% when it
  gets the tools it was trained with (arXiv 2604.00362).
- New: each agent works in its own container with five tools (print_tree, search, open_file,
  apply_patch, exec). Code checks send it back if old tests break or its own test does not show the bug.
- Three agents work on each bug. Plain code chooses: every fix faces the tests of all agents.
- The Git history is removed from the container, so the real fix cannot be looked up.
- A second single AI with more thinking is measured too, so that more thinking is not mistaken for teamwork.
- To save money: practice on 6 of the 18 known bugs (every third), final on 20 new bugs, picked before the first practice run, one run.

### Practice round 1 (6 known bugs)

| | Solved | AI calls | Cost |
|---|---|---|---|
| Smart single AI | 3 of 6 | 7 | less than $0.01 |
| Smart single AI that thinks longer | 3 of 6 | 8 | $0.05 |
| Lean team | 2 of 6 | 20 | $0.01 |
| Agent team | 4 of 6 | 802 | $0.50 |

- Too few bugs to prove anything, and one agent alone also solved 4 of 6. On these bugs the choice between
  three agents added nothing, because all three were always right or wrong together.
- 15 of 18 agents used up their budget before they reached the code checks.
- Agents ran the whole test suite and then tried to repair failures that were there before.
  Solution: a check_work tool that only reports newly broken tests. The work ends when it passes.
- pylint-4970: all three searched until the budget was gone and never wrote a fix.
  Solution: a warning at 40% of the budget if nothing is changed, and a forced check at 70%.
- pytest-7205: the general fix changes output that old tests expect, so the agents took it back.
  Not changed: the system has to trust the old tests.
- Round 2 uses 6 other known bugs, so that the changes are not tested on the bugs that led to them.

### Practice round 2 (6 other known bugs)

| | Solved | AI calls | Cost |
|---|---|---|---|
| Smart single AI | 3 of 6 | 6 | less than $0.01 |
| Smart single AI that thinks longer | 3 of 6 | 7 | $0.04 |
| Lean team | 4 of 6 | 17 | $0.01 |
| Agent team | 4 of 6 | 803 | $0.35 |

- Both rounds together (12 known bugs): agent team 8, lean team 6, smart AI 6, longer thinking 6.
- matplotlib-25311: only one of three agents was right, and the code chose that one.
- matplotlib-26208: all three read code until their steps were gone and wrote no fix.
  Solution: the instructions say to run the example and print instead of reading on, and after 70% of the
  budget an agent without a fix loses its search tools.
- matplotlib-23476: all three made the same fix in a different place than the real one. Their own test passed,
  the hidden test did not. Not changed.

### Rules for the final test (written before it)

- The first 20 bugs of big_bugs.json, one run. Nothing is changed afterwards.
- The system that solves the most becomes the main version. If two are equal, the cheaper one wins.
- The result is reported whatever it is, also if the agent team loses.
