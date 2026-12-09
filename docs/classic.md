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
* jellyfish (7): Jellyfish()
