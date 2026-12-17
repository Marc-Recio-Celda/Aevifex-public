# Brief: block 3 · attention
<!-- not paths: the files this brief names are the run's inputs, which the harness writes into the copy it audits -->

Your question: **does each call load what makes a difference, and nothing else?** Read `tests.md` and `measures.md`: what each session read against its budget, the pointers that fired when they should and when they should not, and the outcome cases. Then the budgets in `checks.json`. Where you propose a way to load less or point better, ground it in the library's cards on attention and context (the notes on context engineering and agent evals, and the cards they cite), and name the card.

Name each piece of what loads that you suspect adds nothing: the audit reruns the cases without it, and a piece whose removal makes nothing worse becomes a proposal to remove it.
