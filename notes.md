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
