# Retrieval experiments (dev set, 14 questions)

Tuned on the dev set, so these numbers are optimistic. A held-out set is still needed.

BM25, Recall@5 / MRR: original 0.214 / 0.179; without test files 0.250 / 0.193;
without stopwords 0.357 / 0.286; without both 0.500 / 0.405. Test files were 41% of the original top 5.
The variants were measured offline with the same chunking and metric code.
