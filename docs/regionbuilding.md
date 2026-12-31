---
icon: simple/markdown
---

# Region Building Techniques

I've split region building techs into two categories: basic ones and growth paths.
The basic ones are as the name suggests: the more simple-logic techniques.
Growth paths are more complicated and also the most computationally intensive bottleneck
in the solver. Will discuss more in the following sections.

The descriptions and examples are for a 9×9 puzzle: regions of 9 cells, digits 1 to 9, and 45 as
the sum of every row, column and region (the "house total"). A puzzle of size n has regions of
n cells, digits 1 to n and a house total of 1+2+...+n, e.g. 21 for a 6×6 puzzle.

Note that the solver internally begins by assigning each cell to its own region.
So whenever you see "region" you can typically assume it also applies to a single cell.

## "Basic" techniques

* Region is Complete (1)
	* region has 9 cells, so we can draw borders around the outside
* One Way Out (1)
	* A cell has borders on three sides, so must connect to the cell on its 4th sides
* One Way Out Subregion (1)
	* The same technique, but applying to a subregion (this is needed when a region consists of two currently disconnected parts)
	* e.g. a spire combined two cells that aren't next to each other yet: each part must grow until they meet, so if one part has only one free neighbour, that neighbour joins the region.
* Surrounded (1)
	* all possible cells that a region could grow to belong to the same region, so the two must be connected
* Shared Digits (1)
	* two regions with the same solved digits cannot be connected.
* Shared Digits II (3)
	* a cell whose candidates are all solved in a region cannot be connected to that region
* Clues Exceed 45 (3)
	* the spires from one side that start in a region lie in different lines and each runs until its line leaves the region, so their clues sum to at most 45. Two regions (or cells) whose spires from one side sum to more than 45 together cannot be connected.
	* e.g. (issue #143) a region with R9C7-9 and the clues 12, 24 and 2 below them can't take in R9C6 with the 8 below it: 12 + 24 + 2 + 8 = 46.
	* Path Breaks Clues finds this too, but it comes late in its difficulty, so the border was drawn much later than a human would draw it.
* One Way Out II (3)
	* This one looks two steps away. I.e. regardless of whether a cell is connected to any or all of its available neighbours, it will always have to be connected to a cell two steps away (otherwise there would be less than 9 cells in a region).
* Surrounded II (3)
	* Regardless of a spire's height, its only possible way to grow will be through its neighbouring spire, so the two spires are in the same region.
	* the solver takes the region together with every spire starting in it at its maximum height. If that is still fewer than 9 cells, the region has to grow beyond it. If all cells next to it belong to one other region, the two regions are combined. The cell right after a spire is left out when the spire's height is known exactly (it can't be in the region), but not otherwise: a shorter spire could still let the region reach that cell around its end.
* One Possible Growth Path (3)
	* There's only one possible way for a region to grow to 9 cells.
* All Paths Lead Through (3)
	* The ways a region could grow to 9 cells are its "growth paths" (see below). If another region is part of every one of these paths, the two regions are connected.
	* the solver doesn't list every path for this: it looks for one path that avoids the other region. If there is none, the other region is in every path.
	* e.g. a region in a corner whose only way out goes past a cell of another region: whichever way it grows, it takes that region along.
	* every pair found in the same step is combined at once.
* Only Digit in Reach (5)
	* The region is currently missing digit d. If there is only one cell "nearby" containing that digit, then that cell must be part of the same region.
* Need Cell to Reach Digit (5)
	* All paths which would give the region the digit d pass through the same cell, so that cell must be part of the same region.
	
## "Final Regions" techniques

Once you have found 9 regions which are mutually disconnected, you can call those your
"final regions". Then all remaining cells/regions must be a member of one of those 9 final regions.

* Only Possible Region Connection (1)
	* A region is known to be disconnected from 8 of the 9 final regions, so it must be a member of the 9th region.
* OnlyPossibleRegionForCell (1)
	* Same thing, but at the cell by cell level
* Nine Disconnected Regions (3)
	* Checks to see if there are 9 regions (containing >=2 cells) which mutually must be disconnected from each other.
	* If so, these are classified as the 9 final regions.
	* in smaller puzzles it looks for as many regions as the puzzle has rows, e.g. 5 regions in a 5x5 puzzle. The same goes for Seeding I and II (e.g. 4 regions + 1 cell, 3 regions + 2 cells).
* Seeding I (5)
	* Checks to see if there are 8 regions (containing >=2 cells) + 1 cell mutually disconnected to make final regions.
* Seeding II (7)
	* Checks to see if there are 7 regions (containing >=2 cells) + 2 cells mutually disconnected to make final regions.	

## Growth Paths

Commonly when solving crust puzzles, the human will mentally (or by colouring or trial and error or etc.)
check to see if two regions/cells can be connected. The solver does this with "growth paths": the ways a
region can grow to exactly 9 cells, taking every region it touches along as a whole.
Each path makes one possible complete region, and there are logic checks to see if it is impossible.

* If no possible path of a region contains another region, the two must be disconnected.
* If *all* possible paths of a region contain another region, the two must be connected.

This used to be one technique, Path Checking, that ran all checks at once. One step could disconnect
hundreds of pairs of regions without telling why (issue #60). Now there is one technique per reason:

* Region Out of Reach (3)
	* there is no path at all between two regions: joining them would take more than 9 cells, counting both regions and the shortest way between them (around borders, and with every region on the way).
	* this is the simplest and by far the most common reason, so it comes before the others.
* Path Cuts Off Cells (3/5/7/9)
	* the path would cut off a group of cells that can't be divided into complete regions, because its size isn't a multiple of 9.
* Path Smothers Region (3/5/7/9)
	* the path would leave another region without enough cells to grow to 9, or cut off two chunks of the same region from being able to meet up.
* Path Breaks Clues (3/5/7/9)
	* the path would make a spire taller than its killer combos allow, or the clues on one side of the resulting region and the smallest (largest) candidates of its other cells would add up to more (less) than the house total (45).
* Path Loses Digit (5/7/9)
	* the resulting region would not contain all 9 digits, or it would cause a row/column to be missing a digit.
* Path Breaks Blind Spots (5/7/9)
	* in the resulting region every spire has a known height: it runs until the line leaves the region. Looking from one side, the cells of the region outside that side's spires ("blind spots") must sum to the house total (45) minus that side's clues. Their digits are also limited by the killer combos of the spires from the other sides that cover them. If no digits fit, the region is invalid.
	* e.g. a region of R6C7 + R6789C89 with 24 and 15 at the bottom of C8 and C9: the blind spot R6C7 would be 45-24-15 = 6. But R6C7 is also in the 24 from the right of R6, which has 3 cells in this region and so can only be 7, 8 or 9.
* Path Cages Clash (7/9)
	* the blind spot sums and spire overlap sums of the resulting region are cages of their own. The same goes for every complete region. Where a cage of the resulting region and a cage of a complete region share a row or column, they need different digits there. If no way to fill the two cages gives them different digits, the region is invalid.
	* e.g. a region of R7C6 + R8C5-6 + R9C5-6 + R7C8-R9C8 + R9C7 with 14 and 24 at the bottom of C6 and C8: its blind spots R8C5+R9C5+R9C7 would be 45-14-24 = 7 = 1+2+4, so R9C5 and R9C7 would be two of 1, 2 and 4. But the complete region R7C4 + R8C1-4 + R9C1-4 has R8C4 - (R9C1+R9C2+R9C3) = 1 (see Spire Overlap Sums), so R9C1-3 are 1+2+3, 1+2+4, 1+2+5 or 1+3+4. These always use two of 1, 2 and 4 as well.
* Paths All Fail (5/7/9)
	* the rare rest: every path is impossible, but not all of them for the same reason. E.g. of two ways to join two regions, one cuts off cells and the other breaks the clues. It uses the checks of all techniques above that have its difficulty or a lower one.
	* it comes after them, so it only runs when no single reason is enough. Keeping several reasons in mind is harder, so it starts at difficulty 5.

The difficulty is based on the number of paths before the checks ("naive" paths), i.e. how many a human
would have to think through:

* difficulty 3: max number of naive paths = 5
* difficulty 5: max number of naive paths = 10
* difficulty 7: max number of naive paths = 15
* difficulty 9: any number of naive paths (in practice I set the max to 50, otherwise the solver will get stuck as the problem becomes computationally difficult)

Difficulty 9 for a human in practice would essentially equate to trial and error (imagine
having to check 50 different paths). 

In practice a human would never check every single pair of regions or cells.
They would only scan here or there until they find a relevant deduction.
But, since the solver doesn't know in advance which pairs will be useful, it
does indeed look at every one (only for pairs of regions which are not already known to be disconnected).

The solver doesn't list every growth path up front (in an open grid that can be hundreds of
thousands per region). Each question is answered by a search that stops as soon as the answer is
known: e.g. "are there at most 5 naive paths between these two regions?" stops at the 6th path,
and only paths through the other region are looked at.

## Spires at their maximum height

These look at growth paths as well. The difference is that they take a spire at its maximum possible height,
so all regions on the way are one region. If that is impossible, or if it leaves another region without a
possible growth path, the spire is at least one cell shorter.

This used to be one technique, Height Checking, that ran all checks at once. Now there is one technique
per reason, as for the growth paths:

* Height Overfills Region (3)
	* the regions that the spire would join have more than 9 cells together.
* Height Cuts Off Cells (3/5)
	* the spire's region would be complete and cut off a group of cells that can't be divided into complete regions. Or every path left for another region would do so.
* Height Smothers Region (3/5)
	* another region would have no way left to grow to 9 cells, or only ways that leave a third region without enough cells.
	* e.g. a spire whose maximum height would take it into the only cell through which another region can grow.
* Height Breaks Clues (3/5)
	* the spire's region would be complete, or another region could only be completed, in a way that makes a spire taller than its killer combos allow, or that can't sum to the house total (45).
* Heights All Fail (5)
	* the rare rest: every way left for a region is impossible, but not all of them for the same reason, or because of its digits or blind spots. It uses the checks of Paths All Fail (5).

The difficulty depends on the number of naive paths, as above.

## Enclosed Areas

The techniques above only look at regions with few enough paths. For regions with many paths,
this checks single cells instead: what would happen if the region took a cell next to it?

* every other region lies within one group of the cells outside the region. So a group of fewer than 9 cells
that the region cuts off can't hold another region: all of its cells have to join the region.
Cells that join take their whole region along, which can cut off more cells.
* the cell is impossible for the region if it would then have more than 9 cells, two cells that are
disconnected from each other, or a spire taller than its maximum height.
* e.g. a region of R1C5-R3C5 with a complete region at R1C1-R4C2 + R4C3. If it took R3C4, it would cut off
R1C3-R3C3 and R1C4-R2C4, which would have to join it. Then the 4 at the top of C4 would have 3 cells
(R1C4-R3C4), but it has at most 2. So R3C4 is disconnected from the region.
* Enclosed Areas (5): if the region would then be complete (9 cells), it is checked like a growth path at
difficulty 5 as well: its spire sums, digits and blind spots.
* e.g. a region of R1C7-R2C7 with 10 at the top of C7, 10 at the top of C9 (R1C9-R2C9) and 20 on the right of
R3 (R3C7-R3C9). If it took R3C7, it would take the 20 along and cut off R1C8-R2C8 and R1C9-R2C9, so it would be
the whole box. Its blind spots from the top, R1C8-R3C8, would then sum to 45 - 10 - 10 = 25, but three cells
are at most 9 + 8 + 7 = 24. So R3C7 is disconnected from the region, and the 10 at the top of C7 is 2 long.





## Closed Patches

Found by h4nv (issue #129). A closed patch is a group of free cells (cells not in a region of 2+ cells yet)
that is fenced in: borders and the regions around it, no free cell outside it can join a cell of it.

* every region with cells in the patch is either one of the regions around it, grown into the patch, or a
new region of 9 free cells, which then lies entirely inside the patch. A region around the patch can take
at most as many cells as it has room left (9 minus its size). So: cells of the patch = cells the regions
around it take + 9 × the new regions.
* if the regions around the patch have room for fewer cells than the patch has, there is at least one new
region in it, and the regions around it can take only the cells that are left over. In the other direction,
the most new regions there can be leaves a number of cells the regions around it have to take.
* Closed Patch (3): with these numbers
	* a region around the patch that can take only some of its room inside the patch has to grow outside it as
	well. If it has only one cell outside the patch to grow to, it takes that cell.
	* a region around the patch that has to take all of its room inside the patch is complete without any cell
	outside it: it is disconnected from everything outside the patch.
	* if the patch is only new regions, no region around it takes a cell of it.
	* two regions around the patch in one region have room for 9 cells fewer. The first two rules only apply
	when that can't happen: the two regions are disconnected, or together they would have too little room.
* e.g. bottom clue 36 in C7 (R4C7-R9C7, 6 cells) and 20 on the right of R3 (R3C7-R3C9, 3 cells, closed below).
R4C8-R9C9 is a closed patch of 12 cells, but the two regions have room for only 3 + 6 = 9 of them. So 9 of the
cells are a new region, and only 3 are left for the two regions. The region of R3C7-R3C9 needs 6 more cells, so
at least 3 of them come from outside the patch, and its only cell outside the patch is R3C6: R3C6 joins it.
* e.g. a closed patch of R6C1-R8C2 (6 cells) between two regions that each have room for 3 more cells: there is
no new region in it, so both regions take 3 cells of the patch and are complete with them. They are disconnected
from all cells outside the patch, which draws the borders between C3 and C4 in R5-R9.
