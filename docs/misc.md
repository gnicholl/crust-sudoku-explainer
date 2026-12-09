---
icon: simple/markdown
---

# Miscellaneous Techniques

* Locked In Reachable (5)
	* For a region missing a digit d, it looks for all cells containing d that could be added to the region. If these cells are in the same row or column, then you can eliminate d from the rest of that row or column.

## Trial and Error-Style Techs

Most misc techniques are trial and error-style. These techniques are the most rough and least tested currently,
as I've been focusing on the more logic-based techniques.

* Geometric Forcing
	* Tries to grow a region by 1 cell, checks to see if there's a contradiction using only basic geometric techs.
* TryCombiningRegions
	* Tries to combine two regions and looks for contradiction
* TryDisconnectingRegions
	* Tries to disconnect two regions and looks for contradiction
* Bifurcation
	* Cell with only two possible values. Try one and look for contradiction.