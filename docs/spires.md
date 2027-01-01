---
icon: simple/markdown
---

# Spire Techniques

The surrounding clues in a crust puzzle represent the sum of cells up
until the first jigsaw border is hit. Thus each clue is similar
to a killer cage, but where we don't yet know the length of the cage.
For lack of a better term, I've been calling this unknown-length
killer cage a "spire". A great deal of the crust techniques will be based around these spires.
Specifically determining the "height" of each spire as well as the valid digits given
possible killer combinations.
The descriptions and examples are for a 9×9 puzzle: regions of 9 cells, digits 1 to 9, and 45 as
the sum of every row, column and region (the "house total"). A puzzle of size n has regions of
n cells, digits 1 to n and a house total of 1+2+...+n, e.g. 21 for a 6×6 puzzle.

I list those implemented here with difficulty level in brackets:

* Starting Spires (1)
	* the first region-building step in any solve, we create initial regions based on the clues. E.g. a clue of 24 must include at least 3 cells, so we can combine the first three cells into a region. When they overlap, we can combine multiple spires together.
* Small Clues (1)
	* 1 and 2 clues can be solved immediately
	* other clues <10 we can make simple inferences: e.g. the first cell in a 7 spire can't be 8 or 9. The second cell in a 7 spire can't be 7.
* Last Cell in Sum (1)
	* If we know the height of the spire is n, the clue is Y and n-1 cells have already been solved, then the last cell must be Y minus the sum of the solved cells.
* Sum Matches Clue (1)
	* If n solved cells in the spire add up to the clue, we know that the height of the spire must be n.
* Connection Extends Height (1)
	* This just says that if the first n cells in a spire are known to be in the same region, then the height of the spire must be at least n.
* Minimum Height In Region (1)
	* The other way round: if the height of the spire is at least n, its first n cells are in the same region.
* Height Known (1)
	* If n is the only possible height for the spire, then you can draw a border.
	* Conversely, if a border is drawn after n cells, then the height of the spire must be n.
* Killer Combos Adjust Height (1)
	* Given the current set of possible killer combinations, we can determine the possible heights for the spire.
	* This is difficulty 1 because it's not actually checking if any killer combos are valid. Other techniques will check the actual validity of killer combos.
* Impossible Height (1)
	* If at heigh h the spire would connect to a cell which we know to be disconnected, then at most the spire can be height h-1.
* Impossible Height II (3)
	* Height h is impossible if the cell at height h+1 is in the same region.
	* The spire only ends where its line leaves the region, so if the next cell is in the region too, the spire carries on.
* Small Clues In Corners (5)
	* when two small-valued clues (3,4,5) are on different sides in the same corner, you can spot short forcing chains
	* e.g. 3 at the bottom of C1 and 3 on the left of R8. If the C1 spire were 2 long, R9C1 + R8C1 = 3 would be 1 and 2, and R8C1 couldn't be 3 alone, so the R8 spire would be 2 long too: R8C1 + R8C2 = 3. Then R9C1, R8C1 and R8C2 are all in the same region, but R9C1 and R8C2 would both be 3 minus R8C1. So the C1 spire is 1 long and R9C1 = 3. The same works with 4 (1+3) and 5 (1+4 or 2+3), with the clues the other way round (C2 and R9) and in every corner.
	* to my knowledge this is only used in kpkp's "slice me nice" puzzle.
* Smothered Fives (5)
	* there are interesting inferences to make when you have a 5 clue next to a 3 or 4 clue
	* a 5 spire that is at least 2 long and next to a 3 or 4 spire, where the only free neighbours of the 5's two cells are the first two cells of the 3/4 spire. The 5's region has to grow through these cells. If the 3/4 spire were 2 long (1+2 or 1+3), all four cells would be in the same region, but every pair of digits making 5 (1+4, 2+3) shares a digit with them. So the 3/4 spire is 1 long: its first cell is the clue.
	* again, only used in kpkp's "slice me nice" puzzle
* Last Cell Out of Spire (5)
	* a region is one cell short of complete, and all its cells are in the spires from one side, whose clues add to X, less than the house total. The missing cell can't be in one of these spires, so it is (house total) - X: no cell of the region can be that digit, and the spires can't grow any further.
	* e.g. a region of 8 cells, all in the spires of 20 and 17 on the left of R1 and R2: the 9th cell is 45 - 20 - 17 = 8, so the region has no other 8.
* Minimum Cells Out of Spire (5)
	* the spire clues for a region adding to less than the house total restricts how high each spire can be.
* Corner Sums (5)
	* Looking at a region sitting in the corner, so that there are spire clues on two sides of it. For every rectangle within the region and sittin on the two borders of the puzzle, if the sum of spire clues on one side is larger, then one of its spires must be taller.
	* this needs every clue on the smaller side. A missing clue on the larger side is fine (its spire still adds something, so the side is only larger), but a missing clue on the smaller side could hide any sum.

## Killer combinations

The remaining spire techniques are all related to killer combinations.
Each one has multiple difficulty levels depending on the number of
combinations one needs to consider.

* difficulty 3: max. 4 possible killer combos
* difficulty 5: max. 8 possible killer combos
* difficulty 7: max. 16 possible killer combos
* difficulty 9: any number of possible killer combos

In practice, a human using these techniques in difficulty 7 or especially 9 
are very likely using pen-and-paper to track killer combinations or
trying a digit to see if it results in a contradiction.

The difficulty is based on the *current* number of possible killer combinations.
For instance, if we know that a spire with clue 7 is height 2, then we would only
count combinations (1,6), (2,5), and (3,4) and it would have difficulty 3.
Whereas if the height of the spire is unknown we would also count
(7) and (1,2,4), making it a difficulty 5.

The thresholds of 4, 8, and 16 are obviously pretty arbitrary!
Any thoughts/opinions there would be appreciated.

### Specific applications of killer combos

There are a few different ways we use killer combos:

* Killer Combos In Spire (3/5/7/9)
	* this is the most basic one: consider combos within a single spire and eliminates digits from the spire if don't match any combos.
	* a combo also has to leave digits for the other cells of the spire's region: the spire is one region with them, so they can't use the combo's digits.
	* e.g. in Spicy Dessert (5×5), the 8 on the left of R5 is 3+5, 1+2+5 or 1+3+4, and R5C1-2 are in one region with R4C1. R4C1 and R5C1 are both 1 or 5, so 1+2+5 would leave no digit for R4C1, and R5C2 can't be 2.
	* if all combos left contain the same digit, it is in the spire, so it is removed from the rest of the row/column and the spire's region. A human finds these locked digits as a result of the reduced list of combos, so they are part of this technique (they used to be the technique Killer Locked Digits).
	* if the height is known, digits that are too small or too large for the sum are removed at difficulty 3, however many combos there are: you don't need the combos to see them. E.g. 19 in 3 cells has 5 combos, but none with a 1, since 1+8+9 is only 18.
* Sandwich Sum: Killer Combos In Between Spires (3/5/7/9)
	* the cells in between two spires across from each other in the same row/column (the "sandwich") hold the digits that are in neither spire, so they must sum to the house total (45) minus both clues. So we can apply killer combinations on this middle area.
	* the heights of the spires don't need to be known: every possible pair of heights gives a sandwich of its own size, and a cell beyond the maximum height of both spires is in the sandwich either way. Such a cell can only hold a digit that fits a killer combo of one of these sandwiches.
	* e.g. column 8 with 15 at the top (at most 3 cells) and 24 at the bottom (at most 4 cells): the sandwich sums to 45 - 15 - 24 = 6 and has 2 to 4 cells, so its combos are (1,5), (2,4) and (1,2,3). R4C8 is in the sandwich whatever the heights, so it can't be 6 or more.
	* the number of combos counted for the difficulty is summed over all possible sandwiches.
	* this also works with a clue on only one end of the row/column: the cells beyond that spire sum to the house total minus its clue (the end without a clue counts as a spire of height 0).
	* e.g. row 8 with 20 on the left and no clue on the right, where the left spire is R8C1-3 and R8C8-9 are 6 and 1: R8C4-7 sum to 45 - 20 - 6 - 1 = 18. With R8C6 = 2 and R8C5, R8C7 both from 3, 4, 5, those two add up to at most 9, so R8C4 is at least 18 - 2 - 9 = 7 and can't be 5.
	* the sum of the sandwich also limits how many cells it can have: n different digits are at least 1+2+...+n. Every pair of spire heights whose sandwich has no killer combo its cells can hold is impossible, and a height that is in no possible pair is removed. If that leaves one height, the border after the spire is drawn in the same step. This part is seen without going through the combos, so it is difficulty 3 for any number of combos. (It used to be the technique Sandwich Length.)
	* e.g. in Crust of Void III, R8 has 20 on the left and 20 on the right, and the left spire is at most R8C1-3. The sandwich sums to 45 - 20 - 20 = 5: it is 1+4 or 2+3 (or a single 5), so R8C4 and R8C5, in the sandwich whatever the heights, can't be 5 to 9. And it has at most 2 cells (3 cells are at least 1+2+3 = 6), so the right spire is at least 9 - 3 - 2 = 4 long, and R8C6 is in its region.
	* the digits are then read from the pairs of heights that are left, in the same step: a cell beyond the new maximum heights is in the sandwich either way.
	* e.g. in Crust of Void, R6 has 18 on the left (R6C1-3 or R6C1-4) and 23 on the right (R6C5-9). The sandwich sums to 45 - 18 - 23 = 4, so the left spire can't be 4 long (no room left for the 4), and with height 3 the sandwich is R6C4 alone: R6C4 is 4.
	* if the two clues add up to the house total (45), the sandwich sums to 0: it has no cells, so the spires must meet in the middle. This used to be a technique of its own (Spires Must Meet).
* Virtual Sums (5/7/9)
	* the sandwich of a row/column can contain cells whose sum is already known from a complete region, e.g. its blind spots (see Blind Spot Sums) or the crossing cells of its Spire Overlap Sums. Taking those out as well, the rest of the sandwich sums to the house total (45) minus the clues minus the known sums: a "virtual" cage, used like the sandwich.
	* e.g. column 7 with 10 at the top (R1C7-R2C7) and 15 at the bottom (R7C7-R9C7), and a complete region with 20 and 20 on the right of R3 and R4 whose blind spots are R5C7-R6C7 = 45 - 20 - 20 = 5: R3C7-R4C7 sum to 45 - 10 - 15 - 5 = 15, so they are (6,9) or (7,8).
	* as in the sandwich, every possible pair of spire heights is looked at; the number of combos counted for the difficulty is summed over all virtual cages.
* Sandwich Crossing (5)
	* when the heights of both spires of a row/column are known, its sandwich and its virtual cages are cages with known cells. If all cells of such a cage are in one region, it works like a spire for Killer Combos Crossing: a spire from a side across it, headed in the same region, shares a digit with it only in their crossing cell.
	* e.g. in the same column 7, R3C7-R6C7 sum to 45 - 10 - 15 = 20, all in the region of the 20 on the right of R4 (R4C6-R4C9). The two 20s share exactly the digit of R4C7, so combos of R4 that don't share exactly one digit (a candidate of R4C7) with some combo of the sandwich are removed.
* Region Enters Sandwich (5)
	* a region with no cell in a row/column that can't grow to full size without one has to take a cell of that row/column. That cell is in the sandwich, or the region is the region of one of the two spires. In the sandwich, the cell is a digit of the sandwich's combo that the region's other cells (and the cells of its spires up to their minimum heights) leave free. Every pair of spire heights and combo of the sandwich that allows neither is impossible: this restricts the spire heights and the digits of the sandwich. If the region can't join a spire and can only take one digit from the sandwich, its other cells can't be that digit. A digit in every combo left is in the sandwich, so it can't be in the cells of the row/column that are in none of the sandwiches left.
	* e.g. 24 on the left of R3 (R3C1-3 or R3C1-4) and 20 on the right (R3C6-9 or R3C5-9): the sandwich is a single 1 in R3C4 or R3C5. The region of R1-2C3 can't grow to 9 cells in R1-2, so it takes that 1 and R1C3, R2C3 aren't 1.
	* e.g. with 22 on the left of R3 instead and R1-2C3 = (1,2): the sandwich is a single 3 or two cells with 1 and 2. The region of R1-2C3 already has 1 and 2, so it takes a 3: the sandwich is the single 3 in R3C4 or R3C5 (the right spire covers R3C6), and no other cell of R3 is 3.
* Blind Spot Sums (3/5/7/9)
	* in a complete region the height of every spire starting in it is known: it runs until the line leaves the region. Looking from one side, the region's cells outside that side's spires (its "blind spots") hold the remaining digits, so they sum to the house total (45) minus that side's clues. So we can apply killer combinations on the blind spots.
	* e.g. a complete region of R1C1-4, R2C1-2 and R3C1-3 with 25, 0 and 15 on the left: R2C1-2 (the spire without a clue) sum to 45 - 25 - 15 = 5, so they are (1,4) or (2,3).
* Blind Spot Max (5)
	* the same for a region that isn't complete yet: the spires starting in it use up their clues of the region's house total. The region's cells that can't be in one of these spires (beyond their maximum height, or in lines without such a spire) sum to at most the rest.
	* this holds whatever cells the region still gets: a cell that turns out to be in a spire whose first cell joins the region later is paid for by that spire's clue.
	* e.g. a region with 20 and 20 on the right of R8 and R9 that also has R7C8 (R7 has no clue on the right): R7C8 is at most 45 - 20 - 20 = 5.
* Off-Spire Cells (5)
	* the region's cells outside one side's spires hold exactly the digits that these spires leave, also in a region that isn't complete yet. Each spire takes the digits of one of its killer combos, and no two of them share a digit. If the cells of another region can't have digits that are left (together with the off-spire cells the region already has), the two regions are disconnected. Only cells beyond the maximum heights of the spires count, the others could be in a spire.
	* e.g. (issue #145) in Mozzarella Crust 05 (5×5), the 8 at the bottom of C2 is 3+5 (R4C2 and R5C2). Its region also has R3C3 and R4C3 and needs one more cell, and these three hold the digits left: 1, 2 and 4. R2C3 can only be 3 or 5, so it is in another region.
* Calculated Clue (5)
	* what a spire without a clue can be, looking at a region with other spires that have a clue on the same side. Each of these takes the digits of one of its killer combos. The spire without a clue takes some of the digits left, and the region's other cells need digits as well. That leaves a list of possible heights and digits for it, so its clue would be one sum, or one of a few. The region doesn't have to be complete.
	* it is then used like a spire with a clue: digits that fit none of the possibilities are removed, a digit in all of them is removed from the rest of the row/column and the region, and it crosses other spires as in Killer Combos Crossing.
	* e.g. (issue #142) in Crust of Cubical, the region of R1C4-6, R2C4-6, R3C4 and R3C6 has two spires with a clue at the top, and C5 has none. C5 can only be 45, 46 or 145, so its clue would be 9 or 10. The 4 is always in the spire (R1C5-R2C5 or R1C5-R3C5), so R4C5-R7C5 can't be 4.
* Third Region in Line (5)
	* a row (or column) with a spire from one side and a region at its other end: the row's cells are the spire's (its clue), that region's and those of other regions. The region has at most 45 minus what its cells outside the row sum to at least (its spires there with a known height count with their clues, its other cells with their smallest digit). If the spire's clue and this can't make 45, a third region has cells in the row.
	* if only one region can be that third region (one of its cells is in the row, or a single cell in the row has it as its only other neighbouring region), it is neither the spire's region nor the region at the other end.
	* e.g. (issue #146, Hanson, Toddler Crust by cyboogie, 5x5) 7 on the right of R1 (R1C4-5) and a region R1C1 + R2C1 + R3C1-2 with the 7 on the left of R3 (R3C1-2): it has at most 15 - 7 - 1 = 7 in R1, and 7 + 7 < 15. Between them, R1C3 is in the region of the 7 at the top of C3 (R1C3, R2C2, R2C3), and R1C2 can only join that region or the one at the end. So the 7 at the top of C3 is a region of its own in R1: it is disconnected from the 7 on the right of R1 (and from the region at the other end).
* Spire Overlap Sums (3/5/7/9)
	* the rule of 45 for spires from different sides of a complete region. Adding up their clues counts every cell of the region once per spire it is in: a cell where a row spire crosses a column spire counts twice, a cell in none of them not at all. As the region's digits sum to the house total (45), the crossing cells minus the cells in none of the spires equal the clues minus the house total.
	* e.g. a complete region of R7C4 + R8C1-4 + R9C1-4 with 24 on the left of R8 and 22 at the bottom of C4: they cross at R8C4, and R9C1-3 are in neither. So R8C4 - (R9C1+R9C2+R9C3) = 24 + 22 - 45 = 1. R9C1-3 are at least 1+2+3, so R8C4 is at least 7, and as R8C4 is at most 9, R9C1-3 are 1+2+3, 1+2+4, 1+2+5 or 1+3+4.
	* the number of combos counted for the difficulty is the number of ways to pick the digits of the crossing cells and of the cells in none of the spires.
* Spire Overlap Minimum (5)
	* the same for a region that isn't complete yet. The cells in none of the spires aren't known yet, but they sum to at least 0, so the crossing cells sum to at least the clues minus the house total.
	* only used when it's clear which cells are crossing cells: every cell that two of the spires can reach (within their maximum heights) must already be in them (within their minimum heights).
	* e.g. in Crust of Void III, the region with 20 on the right of R1 and R2 and 20 at the top of C8 (each spire at least 3 long) has R1C8 + R2C8 ≥ 20 + 20 + 20 - 45 = 15, so both are 6, 7, 8 or 9.
* Spire Overlap Minimum in a line (7)
	* two Spire Overlap Minimum cages of different regions in the same row or column need different digits in all their cells. If that keeps a cage at exactly its minimum, the region's cells in none of the spires sum to 0: the region has no cells outside its spires, and can't take a cell the spires can't reach. A spire that has all of the crossing cells keeps only the killer combos where they make exactly the minimum.
	* e.g. in Crust of Void III, the same holds for the region with 20 on the right of R8 and R9 and 20 at the bottom of C8: R8C8 + R9C8 ≥ 15. All four cells are in C8, and 6+7+8+9 = 30, so both pairs are exactly 15. Both regions are just their three 20-spires, and R7C8 (+ R6C8) = 20 - 15 = 5.
* Killer Locked Digits by height (5)
	* for a cell that is in the spire for some heights and beyond it for others: a digit can't be in the cell if, for every height, it is in none of the combos (cell in the spire) or in all of them (cell beyond the spire, the digit is already used in the line).
	* e.g. in Crust of Void III, the 20 at the top of C8 is R1C8-R3C8 = 569 or 578, or R1C8-R4C8 = 1469, 1478, 2369 or 2378. R4C8 can't be 5: if the spire is 4 long, it has no 5; if it is 3 long, the 5 is in R1C8-R3C8.
* Killer Combo Combos (3/5/7/9)
	* Looks at combinations of killer combos from two spires to see if any are invalid.
	* two spires from the same side whose first cells are in the same region: all their cells are in that region, so they can't share a digit. A combo of one spire that shares a digit with every combo of the other is removed.
	* the difficulty is based on the number of pairs of combos (combos of the first spire times combos of the second).
	* the pairs that fit also tell how many cells the two spires take at least. If that would fill the region to 9 cells, it can't take anything else, so it is disconnected from every region that isn't part of the two spires.
	* a digit that is in every pair that fits is in one of the two spires, so it is removed from the other cells of the region. E.g. (h4nv) in Crust of Void IV, the 17 at the bottom of C4 is 179, 359 or 368, and the 10 at the bottom of C6 is 19 or 28. Together they always have both the 8 and the 9, so R8C7 and R9C7 in the same region can't be 8 or 9.
* Killer Combos Crossing (5)
	* a row spire and a column spire headed in the same region: all their cells are in the region, so they share a digit only in the cell where they cross. A pair of combos fits only if it shares exactly one digit (a candidate of the crossing cell) when both spires reach that cell, and no digit when they don't. Combos (of any height) without a fitting combo of the other spire are removed.
	* e.g. in Crust of Void III, the 20 at the bottom of C8 is 569 or 578 (3 long) or 1469, 1478, 2369 or 2378 (4 long), and crosses the 20 on the right of R9 at R9C8 (6-9). If R9 were 4 long (1469, 1478, 2369 or 2378), it would share two digits (6 and 9 or 7 and 8) or none with every combo of C8. So R9 is 3 long and the bottom right region can't take R9C6.
	* the pairs that fit also say where each digit is: a cell of the region can only be a digit if some pair allows it (the cell is in a spire whose combo has the digit, or in neither spire while neither combo has it). E.g. (issue #129, h4nv) 22 on the right of R7 (R7C7-9) and 14 at the bottom of C7 (R7C7-R9C7) in the bottom right box: R7C7 = 5 (R7 589, C7 356), 6 (679, 356) or 7 (679, 347). The 6 is always in one of the two spires, so the box's other cells R8C8, R8C9, R9C8 and R9C9 can't be 6.
* Killer Combo Combos II (3/5/7/9)
	* Same, but looks at two spires across from each other in the same row or column
	* if together they have at most 9 cells, they don't overlap, and the row/column can't repeat a digit, so they can't share one. If they would have more than 9 cells, they overlap: the whole line is then one region, and both spires run across all 9 cells (both combos are 1-9). Combos without a fitting combo of the other spire are removed.
	* e.g. 9 on the left and 8 on the right of a row: if the left spire is 2+7, the right spire can't be 1+7.
* Killer Forcing (3/5/7/9)
	* Checks to see if any killer combos would cause a contradiction in the rest of the row or column.
	* E.g. a spire with clue 4 can't be two cells of 1-3 if there is another cell in the row which can only be 1-3.
	* from difficulty 5 on, also in the rows and columns that cross the spire's region: the other cells of the region can't have the combo's digits either. E.g. (h4nv) in Crust of Void IV, if the 17 at the bottom of C4 were 3+6+8, R8C5 and R9C5 (same region) could only be 2 or 4. R7C5 is 2 or 4 as well, so C5 would have three cells for two digits.
* Killer Interactions (5/7/9)
	* a generalization of Killer Combo Combos, looking at 3 or more spires in the same region.
	* three or more spires from the same side whose first cells are in the same region: no two of them can share a digit. A combo is kept only if the other spires have combos that, together with it, use different digits throughout.
	* the difficulty is based on the number of ways to pick one combo for each of the spires.