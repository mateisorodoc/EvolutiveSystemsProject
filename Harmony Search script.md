# Harmony Search — presentation script

Popovici Andrei & Sorodoc Matei · Evolutive Systems · Prof. H. Vălean

About 10 minutes in total: **Andrei, slides 1–6 (~5 min)**, **Matei, slides 7–13 (~5 min, including a ~1 min live demo)**.
Word counts are set for a slow-to-medium pace (about 120 words per minute). Text in *[brackets]* is a stage direction, not to be read.

---

## PART 1 — Popovici Andrei

### Slide 1 — Title (~20 s)

Good morning. I am Andrei, and together with Matei we will present our project on Harmony Search, a metaheuristic inspired by musical improvisation. We will explain how the algorithm works, and then show how it behaves on a classic test problem, the Rastrigin function.

### Slide 2 — The problem (~50 s)

Let us start with the problem. We want to find the minimum of the Rastrigin function. The formula has two parts: a bowl, the sum of x squared, and on top of it a cosine term that adds ripples.
*[point to the picture]* This is what it looks like in two dimensions. The global minimum is at the origin, where f equals zero. But around it there is a whole grid of local minima: about 121 in two dimensions, and tens of billions in ten dimensions.
A gradient method would simply roll into the nearest dip and stop there. So we need a global search that does not use derivatives. Our question is: how does Harmony Search balance exploration of the whole space with exploitation of the good regions it has already found?

### Slide 3 — The musical analogy (~55 s)

Harmony Search was proposed by Geem, Kim and Loganathan in 2001. The idea comes from jazz improvisation.
Each musician in a band corresponds to one decision variable. The note that a musician plays is the value of that variable. All the notes together form a harmony, which is one candidate solution, and the quality of the harmony is the objective function.
The musicians also remember the good harmonies they played before. This is the Harmony Memory.
When a musician improvises, there are three options: play a note from memory, play a note from memory but slightly changed, or play a completely random note.
The key point is that each variable is decided separately. So a new solution can combine values coming from many different stored solutions.

### Slide 4 — Parameters and initial memory (~50 s)

The algorithm has five parameters. HMS is the size of the memory: how many harmonies we keep. HMCR is the probability to take a value from memory. PAR is the probability to adjust that value, and bw, the bandwidth, is the largest adjustment. Finally, NI is the evaluation budget. The values on the right are the classic setting we used: 20, 0.9, 0.3, 0.2 and 2000 evaluations.
The Harmony Memory is simply a matrix: each row is one solution and its objective value. At the start, it is filled with random points from the domain.
*[point to the frame]* Here you see the 20 random starting points on the surface, and the same points in the table. The best is shown in green and the worst in red.

### Slide 5 — Improvisation (~55 s)

Now the main step: we build a new harmony, one variable at a time.
For each variable j, with probability HMCR we copy the value of variable j from a randomly chosen harmony in the memory. Otherwise, with probability one minus HMCR, we choose a completely random value.
Notice that the random harmony is drawn again for every variable. This works like a crossover with many parents.
The random choice is also important: it is the only way to put completely new values into the memory, so the whole domain stays reachable.
*[point to the frame]* In this frame from our application, the x value is copied from harmony number 15 and the y value from harmony number 17. The new point is where the two yellow lines cross.

### Slide 6 — Pitch adjustment and update (~60 s)

The third operator is pitch adjustment. Only for values taken from memory, with probability PAR, we add a small random step, at most bw in either direction. *[left frame]* The orange line shows y being moved by a small amount. This is a local move: it fine-tunes a good value.
Then we evaluate the new harmony and decide whether to keep it. *[right frame]* We compare it with the worst harmony in the memory. If the new one is better, it replaces the worst one. Otherwise, it is discarded.
Because we only ever remove the worst solution, the memory can never get worse. In evolutionary terms, this is an elitist, steady-state replacement.
These three steps are repeated until the budget is used. Matei will now put everything together and show the results.

*(Part 1: about 620 words.)*

---

## PART 2 — Sorodoc Matei

### Slide 7 — The complete loop (~50 s)

Thank you, Andrei. Here is the complete algorithm. First, we fill the memory with random solutions. Then, until the budget is used, we build each variable from memory, with a possible pitch adjustment, or at random. We clip the point to the domain, evaluate it, and replace the worst harmony if the new one is better.
The table on the right is useful to understand the behaviour. With the classic setting, each variable is copied unchanged 63 percent of the time, copied and adjusted 27 percent of the time, and random only 10 percent of the time. So the algorithm mostly reuses what it knows, but it never stops exploring completely.
Each iteration costs only one function evaluation, which is good for expensive problems.

### Slide 8 — Exploration vs. exploitation (~55 s)

Each parameter moves the balance between exploration and exploitation. A higher HMCR means more reuse of good values. But if HMCR is exactly one, no new value can ever enter the memory, and the search stagnates. PAR and bandwidth control the local fine-tuning: if the bandwidth is too small, the algorithm cannot jump out of a dip. A small memory converges fast, but often too early.
If we look at Harmony Search as an evolutionary algorithm, memory consideration is a multi-parent crossover, pitch adjustment is a mutation, and replacing the worst is steady-state, mu plus one selection.

### Slide 9 — Our implementation (~35 s)

Briefly about our implementation. The algorithm itself is about fifty lines of Python and NumPy. We record every iteration, so the search can be replayed step by step.
On top of it, we built a small application: the animation is made with ManimGL and placed inside a Qt window. It has an Explain mode, which animates one run in detail, and a Compare mode, which runs two parameter settings side by side with the same seed and the same budget.

### Slide 10 — Experiment 1 (~45 s)

In the first experiment we compare two settings in two dimensions. Run A uses the classic parameters. Run B, which we call "stuck", has a memory of only 5, HMCR equal to one, so no random values, and a very small bandwidth.
*[point to the frame]* Run B converges very quickly, but to a local minimum, with f close to 5. Run A keeps improving and reaches the global region.
Over 30 seeds, the classic setting reached f below 0.01 in 25 runs. The stuck setting never did, and a purely random search never did either.

### Slide 11 — Experiment 2 (~45 s)

In the second experiment we moved to ten dimensions, which is much harder. With 20 thousand evaluations and 20 seeds, the classic setting reached a mean of about 1.1, while the other two stayed above 40.
The plot shows the effect of HMCR alone. With a low HMCR, the algorithm is close to random search. With HMCR equal to one, it freezes. The best results are around 0.9. So the algorithm works best when it trusts its memory a lot, but not completely.

### Slide 12 — Live demo (~60 s)

*[switch to the application]*
Now a short live demo. In Explain mode, I will advance one step: you can see the value copied from memory, the pitch adjustment, and the comparison with the worst harmony.
*[press Step a couple of times, then switch to Compare and press Play]*
In Compare mode, the yellow run explores and goes down on the convergence plot, while the blue run gets stuck very early.
*[optional: move the HMCR slider of Run A to 1.0]* If I set HMCR to one for the classic run, it also loses its ability to escape.
*[switch back to the slides]*

### Slide 13 — Conclusions (~40 s)

To conclude: Harmony Search builds each new solution variable by variable from a memory, with small adjustments and a few random values. It is simple, with five parameters and one evaluation per step, and it needs no gradient.
On the Rastrigin function, the classic setting found the global region in most runs, while removing the randomness made it fail every time. The balance between HMCR, PAR and bandwidth is exactly the trade-off between exploration and exploitation, and it depends on the problem.
As future work, we could test adaptive variants such as Improved Harmony Search and Global-best Harmony Search, and compare with other algorithms at the same budget.
Thank you for your attention. We are happy to answer your questions.

*(Part 2: about 900 words including the demo directions; about 750 spoken words.)*

---

## Likely questions (short answers)

- **Why replace only the worst, not the oldest?** It keeps the memory elitist: the best solution is never lost, and the average quality improves monotonically.
- **How is HS different from a GA?** Each variable can come from a different parent (not two parents), only one child per iteration, and it replaces the worst. The operators are very close to an evolution strategy.
- **How would you choose the parameters?** Common ranges: HMCR 0.7–0.99, PAR 0.1–0.5, small bw relative to the domain. Our sweep shows HMCR near 0.9 works best here. Adaptive variants change PAR and bw during the run.
- **Does it scale to high dimensions?** Performance drops: in 10-D the classic setting did not reach 0 in most runs with 20 000 evaluations. Larger budgets or adaptive bandwidth help.
- **Why clip to the domain?** A pitch adjustment can push a value outside [−5.12, 5.12]; clipping keeps every candidate feasible.
