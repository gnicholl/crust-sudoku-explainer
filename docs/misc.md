---
icon: simple/markdown
---

# Miscellaneous Techniques

* Locked In Reachable (5)
	* For a region missing a digit d, it looks for all cells containing d that could be added to the region. If these cells are in the same row or column, then you can eliminate d from the rest of that row or column.

## Trial and Error-Style Techs

Most misc techniques are trial and error-style. These techniques are the most rough and least tested currently,
as I've been focusing on the more logic-based techniques.

They all work the same way: assume something in a copy of the puzzle, then keep applying a set of simpler
techniques for a limited number of steps. If the copy runs into a contradiction (e.g. a cell without candidates,
a spire that can't reach its clue, a region that can't get 9 cells), the assumption was wrong, so its opposite is true
in the real puzzle. The step's message tells how many steps the contradiction took ("iters").

* Geometric Forcing (5/7/9)
	* Tries to grow a region by 1 cell, checks to see if there's a contradiction using only basic geometric techs.
	* the geometric techs are only about region shapes, not digits: e.g. Region is Complete, One Way Out, Surrounded, Impossible Height, One Possible Growth Path.
	* if adding the cell (or combining with the region it belongs to) leads to a contradiction, the cell is disconnected from the region.
	* difficulty 5: regions with 8 cells, at most 5 steps. Difficulty 7: regions with 7 or 8 cells, at most 10 steps. Difficulty 9: regions with 2 to 8 cells, at most 30 steps.
* TryCombiningRegions (9)
	* Tries to combine two regions and looks for contradiction
	* if combining two regions (each with 2 to 8 cells) leads to a contradiction, they are disconnected.
	* the copy uses the techniques up to difficulty 5 (without the growth path techniques), for at most 50 steps. The same goes for the next three techniques.
* TryDisconnectingRegions (9)
	* Tries to disconnect two regions and looks for contradiction
	* if disconnecting two regions (each with 2 to 8 cells) leads to a contradiction, they are combined.
* TryExtendingRegion (9)
	* Tries to add a neighbouring cell, which is still a region of its own, to a region with 2 to 8 cells and looks for contradiction
	* like Geometric Forcing, but the copy also uses digits and sums (the same techniques as TryCombiningRegions). If adding the cell leads to a contradiction, the cell is disconnected from the region.
	* e.g. in Crust of Void IV, region 17 has 8 cells and can only take R4C6 or R5C5. With R4C6 the top spire of column 5 stops at height 4, so R1C5 must be 6, which leads to a contradiction. So the region takes R5C5.
* Bifurcation (9)
	* Cell with only two possible values. Try one and look for contradiction.
	* if a digit leads to a contradiction, it is removed from the cell, which leaves the other digit.

The last two are only tried when nothing else makes progress, as they try a lot of assumptions:

* TrySpireHeight (9)
	* Tries each height a spire can still have and looks for contradiction
	* if a height leads to a contradiction, the spire can't have it. E.g. in Moz2 (5x5), the 4 at the bottom of C3 can't be 2 long.
* TryDigit (9)
	* Like Bifurcation, but for cells with more than two candidates: tries each candidate and looks for contradiction
	* if a digit leads to a contradiction, it is removed from the cell. E.g. Moz6 (5x5) has no cell with only two candidates left.