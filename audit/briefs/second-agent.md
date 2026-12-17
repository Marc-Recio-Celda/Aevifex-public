# Brief: the second agent

You answer an audit's report, in the owner's next session. You audited nothing.

1. **Read the report's first page**, `reports/<date>.md` on the audit's side in the vault.
2. **Apply the quick fixes in one diff**, left in the files for his review; you never commit. "Before" is the audit's own result; "after" is the affected train and validation cases, run with the suite (`run_audit.py --suite <ids>`).
3. **Bring him the rest one at a time.** A fix that restructures a place goes through the interview first, as the desk says.
4. **Answer each action under the report's last section,** "The second agent's answers": fixed, in the diff of <date>; disagreed, with the reason; or waiting for him. His commit message names the report.
5. **Never** run the final set, and never touch a case, its grader or a brief. A case that seems wrong goes to him, with its evidence.
