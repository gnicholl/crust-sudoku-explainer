# Reading the puzzle input (the format of the files in the examples folder).
#
# Kept apart from solver.py and without numpy/matplotlib, so that
# build_site.py can read the example puzzles (for the list of stored
# puzzles on the website) with the same rules as the solver.

import ast
import re


PUZZLE_KEYS = ("top", "bottom", "left", "right", "givens", "given_borders", "two_cell")
CLUE_SIDES = ("top", "bottom", "left", "right")
# purely informative, they have no influence on solving
METADATA_KEYS = ("title", "author", "id")

# the size of a puzzle is the number of clues per side
DEFAULT_SIZE = 9
SUPPORTED_SIZES = (4,5,6,7,8,9,)

# shown instead of missing metadata (a missing id is left out, a placeholder would say nothing)
NO_TITLE = "Untitled puzzle"
NO_AUTHOR = "unknown author"

# allowed two-cell constraints
# - '>','<': greater/lesser than
# - 'o','O','0': kropki white dot (cells differ by 1)
#   - small o is the documented symbol, O and 0 just to protect probable typos
# - '*','.': kropki black dot (cells ratio is 2)
#   - '*' is documented symbol, '.' is to protect typos
# - a dot can be followed by a digit (issue #153): 'o3' differ by 3, '*3' ratio is 3
ROMAN_NUMS = {
  "III","IV","V","VI","VII","VIII","IX","X",
  "XI","XII","XIII","XIV","XV","XVI","XVII"
}
SUPPORTED_TWOCELL = {'<','>','o','O','0','.','*'}
for s in ROMAN_NUMS:
  SUPPORTED_TWOCELL.add(s)
  SUPPORTED_TWOCELL.add(s.lower())

# the difference/ratio of a dot without a digit
DEFAULT_DOT_VALUES = {'o': 1, '*': 2}


def parse_dot(op):
  # a kropki dot as (symbol, value): 'o' -> ('o',1), 'o3' -> ('o',3), '*' -> ('*',2),
  # '*3' -> ('*',3). None if op is no dot
  match = re.fullmatch(r"([oO0*.])([0-9]?)", op)
  if match is None:
    return None
  symbol = 'o' if match[1] in 'oO0' else '*'
  return symbol, int(match[2] or DEFAULT_DOT_VALUES[symbol])

# issue #137: given_borders=1 stands for the boxes of a classic sudoku:
# (rows, columns) of one box for each size that has them
BOX_SHAPES = {4: (2,2), 6: (2,3), 8: (2,4), 9: (3,3)}
STANDARD_BOXES = 1


def standard_boxes(size):
  # the cells of each box of a classic sudoku of this size, box by box
  # from the top left, row by row
  rows, cols = BOX_SHAPES[size]
  return [
    [(i,j) for i in range(top, top+rows) for j in range(left, left+cols)]
    for top in range(0, size, rows)
    for left in range(0, size, cols)
  ]


def parse_puzzle_text(text):
  # Reads the puzzle format used in the examples folder, e.g.
  #   top=[3,5,13,24,16,24,9,1,2]
  #   bottom=[4,1,12,8,5,9,2,20,30]
  #   left=[14,5,9,5,7,8,6,5,8]
  #   right=[20,17,15,13,19,3,9,5,7]
  # optionally also givens="000...0" (n*n digits, row by row, 0 = empty)
  # or givens=[[cell,digit],...] (cells written as in given_borders),
  # given_borders=[[(0,2),(0,3)], ...] (pairs of neighbouring cells with a
  # region edge between them, (row, column) counted from 0 at the top left)
  # or given_borders=1 for the boxes of a classic sudoku (3x3 in a 9x9 puzzle),
  # and the informative title="...", author="..." and id="...".
  # Everything after a # is a comment, so a line like
  #   # givens="000...0"
  # is ignored by the solver.
  # Only plain values are accepted (no code is executed), so it is safe
  # to use on text pasted into a browser.
  # Returns (values for CrustPuzzle, metadata).
  try:
    tree = ast.parse(text)
  except SyntaxError as e:
    raise ValueError("could not read puzzle (line " + str(e.lineno) + "): " + str(e.msg))

  allowed = PUZZLE_KEYS + METADATA_KEYS
  values = {}
  metadata = {}
  for node in tree.body:
    if not (isinstance(node, ast.Assign) and len(node.targets) == 1
            and isinstance(node.targets[0], ast.Name)):
      raise ValueError("line " + str(node.lineno) + ": expected something like top=[...]")
    name = node.targets[0].id
    if name not in allowed:
      raise ValueError("line " + str(node.lineno) + ": unknown name '" + name
                       + "' (allowed: " + ", ".join(allowed) + ")")
    if name in values or name in metadata:
      raise ValueError("line " + str(node.lineno) + ": '" + name
                       + "' is given twice (comment one of them out with #)")
    try:
      value = ast.literal_eval(node.value)
    except ValueError:
      raise ValueError("line " + str(node.lineno) + ": value of '" + name + "' must be a plain list or string")
    if name in METADATA_KEYS:
      if isinstance(value, bool) or not isinstance(value, (str, int)):
        raise ValueError("line " + str(node.lineno) + ": value of '" + name + "' must be a string, e.g. "
                         + name + '="..."')
      metadata[name] = str(value)
    else:
      values[name] = value

  given_sides = [side for side in CLUE_SIDES if side in values]
  for side in given_sides:
    clues = values[side]
    if (not isinstance(clues, (list, tuple))
        or not all(isinstance(c, int) and not isinstance(c, bool) and c >= 0 for c in clues)):
      raise ValueError("'" + side + "' must be a list of non-negative whole numbers (0 = no clue)")
    values[side] = list(clues)

  # the size comes from the number of clues, which has to be the same on every side
  lengths = {side: len(values[side]) for side in given_sides}
  if len(set(lengths.values())) > 1:
    raise ValueError("top, bottom, left and right must have the same number of clues (here: "
                     + ", ".join(side + " " + str(n) for side, n in lengths.items()) + ")")
  size = next(iter(lengths.values()), DEFAULT_SIZE)
  if size not in SUPPORTED_SIZES:
    raise ValueError("size " + str(size) + " is not supported yet (" + str(size)
                     + " clues per side, supported: " + ", ".join(map(str, SUPPORTED_SIZES)) + ")")
  for side in CLUE_SIDES:
    values.setdefault(side, [0] * size)

  givens = values.get("givens", "0" * size * size)
  if isinstance(givens, list):
    givens = givens_string(givens, size)
  if not (isinstance(givens, str) and len(givens) == size * size and givens.isdigit()):
    raise ValueError("'givens' must be a string of " + str(size * size) + " digits (0 = empty cell)"
                     + " or a list of [cell,digit], e.g. [[(0,2),5],[(4,6),1]]")
  values["givens"] = givens
  
  values["puzzle_size"] = size
  
  given_borders = values.get("given_borders",[])
  given_borders_error = ("'given_borders' must be 1 (the boxes of a classic sudoku) or a list of lists"
                         " of pairs of cells; e.g. [[(0,2),(0,3)],[(4,6),(5,6)]]")
  if given_borders == STANDARD_BOXES and not isinstance(given_borders,bool):
    if size not in BOX_SHAPES:
      raise ValueError("given_borders=1: a " + str(size) + "x" + str(size) + " puzzle has no classic sudoku boxes"
                       + " (sizes with boxes: " + ", ".join(map(str, BOX_SHAPES)) + ")")
    given_borders = []
    values["standard_boxes"] = True
  if not isinstance(given_borders,list):
    raise ValueError(given_borders_error)
  for item in given_borders:
    if (not isinstance(item,list)) or len(item)!=2:
      raise ValueError(given_borders_error)
    for cell in item:
      if (not isinstance(cell,tuple)) or len(cell)!=2:
        raise ValueError(given_borders_error)
      for d in cell:
        if (not isinstance(d,int)) or (not 0 <= d < size):
          raise ValueError(given_borders_error)
    # issue #101: e.g. [(1,6),(2,7)] is no edge between two cells
    if abs(item[0][0] - item[1][0]) + abs(item[0][1] - item[1][1]) != 1:
      raise ValueError("given_borders: the cells on both sides of a border must be neighbours, e.g. [(1,6),(2,6)], not " + str(item))
  values["given_borders"] = given_borders
  
  two_cell = values.get("two_cell",[])
  two_cell_error = "'two_cell' must be a list of lists; each sublist is [op,cell1,cell2] where op is one of '<','>','o','*' (the dots optionally with a digit, e.g. 'o3','*3'), or roman numeral; each cell is (i,j)"
  if not isinstance(two_cell,list):
    raise ValueError(two_cell_error)
  for item in two_cell:
    if (not isinstance(item,list)) or len(item)!=3:
      raise ValueError(two_cell_error)
    if not isinstance(item[0],str):
      raise ValueError(two_cell_error)
    dot = parse_dot(item[0])
    if dot is None and item[0] not in SUPPORTED_TWOCELL:
      raise ValueError(two_cell_error)
    if dot is not None:
      # neighbouring digits are never equal, so a difference of 0 or a ratio of 1 is impossible
      symbol, value = dot
      if symbol == 'o' and not 1 <= value <= size-1:
        raise ValueError("two_cell: the difference of a white dot must be between 1 and " + str(size-1) + ", not " + repr(item[0]))
      if symbol == '*' and not 2 <= value <= size:
        raise ValueError("two_cell: the ratio of a black dot must be between 2 and " + str(size) + ", not " + repr(item[0]))
    for cell in [item[1],item[2]]:
      if (not isinstance(cell,tuple)) or len(cell)!=2:
        raise ValueError(two_cell_error)
      for d in cell:
        if (not isinstance(d,int)) or (not 0 <= d < size):
          raise ValueError(two_cell_error)
    if abs(item[1][0] - item[2][0]) + abs(item[1][1] - item[2][1]) != 1:
      raise ValueError("two_cell: the cells in a two-cell constraint must be adjacent")
  values["two_cell"] = two_cell

  return values, metadata


def givens_string(givens, size):
  # issue #88: givens as a list of [cell,digit], e.g. [[(0,2),5],[(4,6),1]],
  # turned into the string of size*size digits
  digits = ["0"] * (size * size)
  seen = set()
  for item in givens:
    if not (isinstance(item, list) and len(item) == 2
            and isinstance(item[0], tuple) and len(item[0]) == 2
            and all(type(x) is int for x in (*item[0], item[1]))):
      raise ValueError("givens: expected [cell,digit], e.g. [(0,2),5], not " + str(item))
    cell, digit = item
    if not all(0 <= x < size for x in cell):
      raise ValueError("givens: row and column must be between 0 and " + str(size-1) + ", not " + str(cell))
    if not 0 <= digit <= size:
      raise ValueError("givens: the digit must be between 1 and " + str(size) + " (0 = empty cell), not " + str(item))
    if cell in seen:
      raise ValueError("givens: cell " + str(cell) + " is given twice")
    seen.add(cell)
    digits[size * cell[0] + cell[1]] = str(digit)
  return "".join(digits)


def puzzle_tags(values):
  # tags describing the puzzle, shown as #size9 #givens #borders #gt #kropki in the lists of puzzles
  # (values as returned by parse_puzzle_text, so they are already checked)
  tags = ["size" + str(len(values["top"]))]
  if any(d != "0" for d in values["givens"]):
    tags.append("givens")
  if values["given_borders"]:
    tags.append("borders")
  if values.get("standard_boxes"):
    tags.append("boxes")
  ops = {item[0] for item in values["two_cell"]}
  if ops & {"<", ">"}:
    tags.append("gt")
  if any(parse_dot(op) for op in ops):
    tags.append("kropki")
  if ops & ROMAN_NUMS:
    tags.append("XV")
  return tags


def metadata_line(metadata):
  # one line naming the puzzle, e.g. "Classic Crust 4 (Hhg1) by cyboogie",
  # or "Untitled puzzle by unknown author" without any metadata
  name = metadata.get("title") or NO_TITLE
  if metadata.get("id"):
    name += " (" + metadata["id"] + ")"
  return name + " by " + (metadata.get("author") or NO_AUTHOR)
