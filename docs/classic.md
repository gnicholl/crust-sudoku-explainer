---
icon: simple/markdown
---

# Classic Techniques

Here are the classic techniques currently implemented (difficulty level in brackets).
I also give the python class associated with each one.

* naked singles (1): NakedSingles()
	* a cell with only one candidate left is that digit.
* hidden singles (1): HiddenSingles()
	* a digit that has only one place left in a row, column or complete region goes there. Regions only count once they have all 9 cells: before that, the digit could still be in a cell that joins the region later.
* solved in region (1): SolvedInRegion()
	* This is simply enforcing that digits don't repeat within each region. This is only required because when a digit is solved, we may not yet know all cells included in that region.
* naked doubles (3): NakedDoubles()
	* two cells of a row, column or region with the same two candidates: these two digits go there, so they are removed from the rest of the row, column or region. This also works in a region that isn't complete yet, as its cells can't repeat a digit either.
* locked sets (3): LockedSets() 
	* digits locked in an intersection of a row/column and region
	* e.g. if every cell of row 3 that can still be a 5 is in the same region, the 5 of that region is in row 3, so 5 is removed from the region's cells outside row 3. Cells that don't belong to a region yet stop this, as the 5 could still be in a cell of another region.
* all places see the cell (3): SeenByAllPlaces()
	* if every place left for a digit in a row, column or complete region sees the same cell, the digit goes in one of these places, so that cell can't be the digit. This is locked sets for regions of any shape: the places don't need to share a region with the cell, it can see some of them through its row or column and the others through its region. A region that isn't complete yet counts if none of the cells it can still reach can be the digit (its digit must be among its current cells).
	* e.g. in Crust of Void IV, the 2 in column 8 can only be in R5C8 or R6C8. R6C9 is in the same region as R5C8 and in the same row as R6C8, so it can't be 2. In Crust of Void II this avoids a bifurcation step.
* naked triples (3): NakedTriples()
	* the same as naked doubles with three cells that have only three candidates between them (each cell can have two or three of them).
* hidden pairs and triples (3), hidden quads (5): HiddenSubsets(2,3), HiddenSubsets(3,3), HiddenSubsets(4,5)
	* two (three, four) digits of a row, column or complete region that can only go in the same two (three, four) cells: these cells are those digits, so all their other candidates are removed. Regions only count once they have all 9 cells, as for hidden singles.
	* e.g. in the X-Chain BOSS sudoku (issue #22), the 6 and the 9 of row 7 can only be in R7C8 and R7C9, so these two cells lose their 3, 4 and 7. The naked techniques don't see this: the other side of it is a naked subset of the row's five other free cells. Without it the solver needed a bifurcation step.
* x-wing (3): XWing()
	* a digit has exactly two places left in each of two rows, and these are in the same two columns. The two rows take that digit in these two columns, so it is removed from the rest of both columns. The same works with columns and rows swapped.
* swordfish (5): Swordfish()
	* the same as an x-wing with three rows (or columns) that each have the digit in exactly the same three columns (or rows). (The solver doesn't yet find swordfish where some rows have only two of the three places.)
* naked quads (5): NakedQuads()
	* four cells of a row, column or region with only four candidates between them: these four digits go there, so they are removed from the rest of the row, column or region. E.g. in Crust of Void III, R1C8, R2C8, R8C8 and R9C8 are all 6789, so R3C8-R7C8 are 1-5.
* naked quints (5), naked subsets of 6 or 7 cells (7): NakedSubsets(5,5), NakedSubsets(6,7), NakedSubsets(7,7)
	* the same as naked quads with more cells. In rows, columns and complete regions this is the other side of a hidden subset of the remaining cells (found first), but in a region that isn't complete yet it isn't: e.g. (issue #129, h4nv) a region of 8 cells in which R1C7, R3C7 and R4C7 (28 at the top of C7 with R2C7 = 9: 478 or 568) and R2C8, R2C9 (20 on the right of R2: 47 or 56) only have 4-8 between them. So R1C8 and R1C9, also in the region, can't be 4-8.
* finned x-wing (5): FinnedXWing()
	* an x-wing where one of the two base rows (or columns) has extra candidates outside the two cover columns (the fins). The digit is removed from cells in the cover columns that see every fin. Cells "see" each other if they share a row, a column or a region (as far as regions are known). Also covers "sashimi" x-wings.
* y-wing (5): YWing()
	* a pivot cell with candidates {X,Y} sees two pincer cells with {X,Z} and {Y,Z}: one of the pincers must be Z, so Z is removed from every cell that sees both pincers. Cells "see" each other if they share a row, a column or a region (as far as regions are known).
* xyz-wing (5): XYZWing()
	* a pivot cell with candidates {X,Y,Z} sees two pincer cells with {X,Z} and {Y,Z}: the pivot or one of the pincers must be Z, so Z is removed from every cell that sees the pivot and both pincers. Cells "see" each other if they share a row, a column or a region (as far as regions are known).
* w-wing (5): WWing()
	* two cells with the same two candidates {X,Y} that don't see each other. If a row, column or complete region needs an X, and every cell where it can still go sees one of the two cells, they can't both be X (the house would have no place left for its X). So one of them is Y, and Y is removed from every cell that sees both. The cells for X can also be a group of more than two cells, e.g. in Crust of Void IV: R3C5 and R4C8 are both 14, and in row 1 the 1 can only be in R1C5 or R1C7 (same region as R3C5) or in R1C8 (same column as R4C8), so R4C5 can't be 4. Cells "see" each other if they share a row, a column or a region (as far as regions are known).
* x-chain with 3 links (5): ShortXChain()
	* a chain of cells for one digit whose links alternate between strong (the two cells are the only places for the digit in a row, column or complete region). A region that isn't complete yet also counts if none of the cells it can still reach can be the digit: its digit must then be among its current cells, so for this digit it is "pseudo complete" and weak (the two cells see each other), starting and ending with a strong link. The first or the last cell must be the digit, so it is removed from every cell that sees both ends. With 3 links, this covers the skyscraper, the 2-string kite and the turbot fish.
* jigsaw fish (3/3/5/7): JigsawLockedSets(), JigsawXWing(), JigsawSwordfish(), JigsawJellyfish()
	* a fish between rows (or columns) and regions, sizes 1 to 4. It also works while regions are still being built: a region's cells for a digit include cells that can still join it.
	* regions as base: if k regions can only have a digit in the same k columns, they take all k of that digit in these columns, so it is removed from every other cell in these columns that can't belong to one of the regions.
	* columns as base: if k columns can only have a digit in cells that belong to the same k regions, they take all k of that digit in these regions, so it is removed from every other cell that can only belong to these regions.
	* before the final regions are known, the regions are the ones a cell is in now: regions can still merge, but a cell never leaves its region. So columns as base work as well: k columns need k of the digit, each in a different final region, so the k regions get their digit in these columns. Regions as base then only take complete regions, whose cells are known.
	* e.g. (issue #144, Vica's Chaos Crust #31) the 8s of the two right columns can only be in a light green and a red region: one 8 is in each of them, so the light green region has no 8 outside these columns.
* jigsaw fish + region growth (5/5/5/7): JigsawLockedSetsRegionGrowth(), JigsawXWingRegionGrowth(), JigsawSwordfishRegionGrowth(), JigsawJellyfishRegionGrowth()
	* if k regions take all k of a digit in k columns (see jigsaw fish), every other region must get that digit outside these columns. For a region with 6 to 8 cells, only the ways to grow to 9 cells that reach such a cell are left, and cells that all of them need are added to the region.
* jellyfish (7): Jellyfish()
	* the same as an x-wing with four rows (or columns) that each have the digit in exactly the same four columns (or rows).
* long x-chain (7): LongXChain()
	* the same as an x-chain, with 5 or more links.
