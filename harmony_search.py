"""Classic Harmony Search (Geem et al., 2001).

Analogy: musicians improvise a new chord (solution), note by note.
  - Harmony Memory (HM): the best chords played so far.
  - For each note (variable) of the new chord:
      with prob. HMCR  -> reuse that note from a random chord in memory
          with prob. PAR -> then nudge it slightly ("pitch adjustment", +-bw)
      otherwise        -> play a completely random note
  - If the new chord beats the worst chord in memory, it replaces it.

Every iteration is saved in `history` (with the details of how the new chord was
built) so the demos can replay the search step by step.
"""
import numpy as np


def harmony_search(f, dim, low, high, max_evals=2000,
                   hms=20, hmcr=0.9, par=0.3, bw=0.2, seed=0):
    rng = np.random.default_rng(seed)

    memory = rng.uniform(low, high, (hms, dim))   # harmony memory
    scores = f(memory)
    evals = hms

    history = [dict(evals=evals, points=memory.copy(), scores=scores.copy(),
                    best=scores.min(), new=None, detail=None)]

    while evals < max_evals:
        new = np.empty(dim)
        source = [None] * dim     # memory row each note came from (None = random note)
        adjust = np.zeros(dim)    # pitch adjustment applied to each note
        for j in range(dim):
            if rng.random() < hmcr:                      # 1) memory consideration
                source[j] = int(rng.integers(hms))
                new[j] = memory[source[j], j]
                if rng.random() < par:                   # 2) pitch adjustment
                    adjust[j] = rng.uniform(-1, 1) * bw
                    new[j] += adjust[j]
            else:                                        # 3) random improvisation
                new[j] = rng.uniform(low, high)
        new = np.clip(new, low, high)

        new_score = f(new)
        evals += 1
        worst = int(scores.argmax())
        accepted = new_score < scores[worst]
        if accepted:                                     # replace worst harmony
            memory[worst], scores[worst] = new, new_score

        history.append(dict(
            evals=evals, points=memory.copy(), scores=scores.copy(), best=scores.min(),
            new=new.copy(),
            detail=dict(source=source, adjust=adjust, new_score=float(new_score),
                        worst=worst, accepted=bool(accepted)),
        ))

    return memory[scores.argmin()], scores.min(), history
