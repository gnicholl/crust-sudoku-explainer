# Reading the puzzle input (the format of the files in the examples folder).
#
# Kept apart from solver.py and without numpy/matplotlib, so that
# build_site.py can read the example puzzles (for the list of stored
# puzzles on the website) with the same rules as the solver.

import ast


PUZZLE_KEYS = ("top", "bottom", "left", "right", "givens", "given_borders")
CLUE_SIDES = ("top", "bottom", "left", "right")
# purely informative, they have no influence on solving
METADATA_KEYS = ("title", "author", "id")

# the size of a puzzle is the number of clues per side
DEFAULT_SIZE = 9
SUPPORTED_SIZES = (5,6,7,8,9,)

# shown instead of missing metadata (a missing id is left out, a placeholder would say nothing)
NO_TITLE = "Untitled puzzle"
NO_AUTHOR = "unknown author"


def parse_puzzle_text(text):
  # Reads the puzzle format used in the examples folder, e.g.
  #   top=[3,5,13,24,16,24,9,1,2]
  #   bottom=[4,1,12,8,5,9,2,20,30]
  #   left=[14,5,9,5,7,8,6,5,8]
  #   right=[20,17,15,13,19,3,9,5,7]
  # optionally also givens="000...0" (n*n digits, row by row, 0 = empty),
  # given_borders=[[(0,2),(0,3)], ...] (pairs of neighbouring cells with a
  # region edge between them, (row, column) counted from 0 at the top left)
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
  if not (isinstance(givens, str) and len(givens) == size * size and givens.isdigit()):
    raise ValueError("'givens' must be a string of " + str(size * size) + " digits (0 = empty cell)")
  values["givens"] = givens
  
  values["puzzle_size"] = size
  
  given_borders = values.get("given_borders",[])
  given_borders_error = "'given_borders' must be a list of lists of pairs of cells; e.g. [[(0,2),(0,3)],[(4,6),(5,6)]]"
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
  values["given_borders"] = given_borders

  return values, metadata


def puzzle_tags(values):
  # tags describing the puzzle, shown as #size9 #givens #borders in the lists of puzzles
  # (values as returned by parse_puzzle_text, so they are already checked)
  tags = ["size" + str(len(values["top"]))]
  if any(d != "0" for d in values["givens"]):
    tags.append("givens")
  if values["given_borders"]:
    tags.append("borders")
  return tags


def metadata_line(metadata):
  # one line naming the puzzle, e.g. "Classic Crust 4 (Hhg1) by cyboogie",
  # or "Untitled puzzle by unknown author" without any metadata
  name = metadata.get("title") or NO_TITLE
  if metadata.get("id"):
    name += " (" + metadata["id"] + ")"
  return name + " by " + (metadata.get("author") or NO_AUTHOR)
