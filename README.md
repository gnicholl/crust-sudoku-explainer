Currently, this is not yet a proper python package but rather a collection of python scripts. To use the solver, download `crust_solver.py` and the `src` folder
into the same place on your computer. `crust_solver.py` finds the files in `src` by itself, as long as
they are in the same folder. You can also download the examples folder for example puzzles.

`crust_solver.py` is the main python script which will walk you through how to load a puzzle from a txt file and then run the solver.
You need Python 3.10 or newer, and the only python packages you should need to have installed are `numpy` and `matplotlib`. There is a while loop which will keep attempting techniques until
the puzzle is solved. 
Or, you can use the `do_a_run()` function to solve one step at a time and plot the progress on each step.

You can also run the solver directly in your browser [here](https://gnicholl.github.io/crust-sudoku-explainer/).

Documentation on the logic techniques used in the solver can be found [here](https://gnicholl.github.io/crust-sudoku-explainer/docs/).

This is a very rough and messy work in progress by someone who is not a professional coder. 
Advice and feedback is very much appreciated. :)
You can find me as cyboogie on the SudokuCoach discord.

## Contributors

* [MoxxiManagarm](https://github.com/MoxxiManagarm): browser version of the solver, website structure, code cleanup
