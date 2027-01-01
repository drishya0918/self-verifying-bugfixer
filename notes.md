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
