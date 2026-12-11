---
icon: simple/markdown
---

# Classic Techniques

Here are the classic techniques currently implemented (difficulty level in brackets).
I also give the python class associated with each one.

* naked singles (1): NakedSingles()
* hidden singles (1): HiddenSingles()
* solved in region (1): SolvedInRegion()
	* This is simply enforcing that digits don't repeat within each region. This is only required because when a digit is solved, we may not yet know all cells included in that region.
* naked doubles (3): NakedDoubles()
* locked sets (3): LockedSets() 
	* digits locked in an intersection of a row/column and region
* naked triples (3): NakedTriples()
* x-wing (3): XWing()
* swordfish (5): Swordfish()
* finned x-wing (5): FinnedXWing()
	* an x-wing where one of the two base rows (or columns) has extra candidates outside the two cover columns (the fins). The digit is removed from cells in the cover columns that see every fin. Cells "see" each other if they share a row, a column or a region (as far as regions are known). Also covers "sashimi" x-wings.
* y-wing (5): YWing()
	* a pivot cell with candidates {X,Y} sees two pincer cells with {X,Z} and {Y,Z}: one of the pincers must be Z, so Z is removed from every cell that sees both pincers. Cells "see" each other if they share a row, a column or a region (as far as regions are known).
* xyz-wing (5): XYZWing()
	* a pivot cell with candidates {X,Y,Z} sees two pincer cells with {X,Z} and {Y,Z}: the pivot or one of the pincers must be Z, so Z is removed from every cell that sees the pivot and both pincers. Cells "see" each other if they share a row, a column or a region (as far as regions are known).
* jellyfish (7): Jellyfish()
