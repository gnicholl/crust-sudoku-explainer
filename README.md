This is a solver for "chaos crust" variant sudoku invented by Pruz in the puzzle [Bread Crusts 1](https://sudoku.coach/en/s/8Kcs).
The solver is analogous to sudoku-explainer (SE) for classic sudoku. It attempts to mimic human logic in its solve path and assigns to each
puzzle a difficulty rating based on the most difficult technique used. If it runs out of techniques, it uses a CP-SAT solver as a fallback.

The easiest way to use the solver is through the [web app](https://gnicholl.github.io/crust-sudoku-explainer/).

If you want to play around with it in python, you can download `crust_solver.py` and the `src` folder.
`crust_solver.py` finds the files in `src` by itself, as long as
they are in the same folder. You can also download the examples folder for example puzzles.
`crust_solver.py` is the main python script which will walk you through how to load a puzzle from a txt file and then run the solver.
You need Python 3.10 or newer, and the python packages you should need to have installed are `numpy`, `matplotlib`, and `python-sat`.

Documentation on the logic techniques used in the solver can be found [here](https://gnicholl.github.io/crust-sudoku-explainer/docs/).

Any and all feedback very much appreciated. :)

## Contributors (coding)

* Gradon Nicholls (cyboogie on SudokuCoach and its discord): initial design and implementation of the solver and core techniques, subsequent improvements
* [MoxxiManagarm](https://github.com/MoxxiManagarm): browser version of the solver, website structure, additional techniques, improved speed performance

## Contributors (conceptual)

Thanks very much to hanson, h4nv, Raumplaner, strmckr, GovernorBroadside, and others on the SudokuCoach discord who have spent a great deal of time helping us with working out crust logic and testing the solver.
