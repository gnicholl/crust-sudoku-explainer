

def format_digits(d):
  """Format a digit or a collection of digits for output, e.g. [6,7] instead of (np.int32(6), np.int32(7))."""
  if isinstance(d, (set, frozenset)):
    d = sorted(d)
  if isinstance(d, (list, tuple)):
    return "[" + ",".join(str(int(x)) for x in d) + "]"
  return str(int(d))


# the words of the changes listed (post_...) that the grid doesn't show, see visible_since
INVISIBLE_CHANGES = ("combo =/=", "min height", "max height", "paths removed")


def new_marks():
  # see Technique.mark_clue and the others
  return {"clues": set(), "candidates": set(), "digits": set(), "cages": []}


class Technique:
  def __init__(self,message,difficulty):
    self.difficulty = difficulty
    self.message = message
    self.n_uses = 0
    self.last_changes = []
    self.marks = new_marks()
    # see watches
    self._checked_puzzle = None
    self._checked_counts = None

  def msg(self,verbose=True):
    print("#"+str(self.difficulty)+"# "+self.message,flush=True)
    if verbose:
      for item in self.last_changes:
        print(item,flush=True)
    
  def clear_changes(self):
    self.last_changes = []
    self.marks = new_marks()

  # Issue #120: what a step is based on, marked in the grid of "One step"
  # (see CrustPuzzle.draw): mark only what led to a change that the step made.
  def mark_clue(self,side,i):
    # the clue of a spire whose sum the step uses: an orange circle
    self.marks["clues"].add((side,int(i)))

  def mark_candidate(self,i,j,d):
    # a candidate of the pattern (locked candidates, fish, wings ...): a green dot
    self.marks["candidates"].add((int(i),int(j),int(d)))

  def mark_candidates(self,puzzle,cells,d):
    # digit d in each of these cells where it is a candidate
    for cell in cells:
      if puzzle.is_candidate(*cell,d):
        self.mark_candidate(*cell,d)

  def mark_digit(self,i,j):
    # a solved digit that removes candidates in its region (SolvedInRegion
    # only, issue #131): drawn in orange. In other steps orange digits
    # looked like digits the step had just solved.
    self.marks["digits"].add((int(i),int(j)))

  def mark_cage(self,cells):
    # cells whose sum the step uses (e.g. blind spots): an orange dashed cage
    self.marks["cages"].append(frozenset((int(i),int(j)) for i,j in cells))

  def visible_since(self,n_changes):
    # whether the changes listed since len(self.last_changes) was n_changes
    # show in the grid: candidates, digits, regions and borders do, killer
    # combos, spire heights and growth paths don't. A technique that changes
    # several spires (lines, ...) in one step marks only those with a change
    # in the grid, a mark for a change the grid doesn't show confuses.
    return any(
      not any(word in change for word in INVISIBLE_CHANGES)
      for change in self.last_changes[n_changes:]
    )

  def unset(self,puzzle,cell,d):
    # removes candidate d from the cell (and lists it), returns whether it was one
    if not puzzle.is_candidate(*cell,d):
      return False
    puzzle.unset_candidate(*cell,d)
    self.post_unset_candidate(*cell,d)
    return True
    
  def post_solved(self, i,j,d):
    self.last_changes.append("-----solved: ("+str(i)+","+str(j)+") = "+str(d))
    
  def post_unset_candidate(self,i,j,d):
    self.last_changes.append("-----unset: ("+str(i)+","+str(j)+") =/= "+format_digits(d))
    
  def post_add_to_region(self,reg_id,coord):
    self.last_changes.append("-----"+str(coord)+" assigned to region "+str(reg_id))
    
  def post_disconnect_from_reg(self,coord,reg_id):
    self.last_changes.append("-----"+str(coord)+" disconnected from region "+str(reg_id))
    
  def post_disconnect_regions(self,reg_id_1,reg_id_2):                     
    self.last_changes.append("-----region "+str(reg_id_1)+" disconnected from region "+str(reg_id_2))
    
  def post_set_min(self,side,i,new):
    self.last_changes.append("-----min height for spire "+str((side,i))+" = " + str(new))
    
  def post_set_max(self,side,i,new):
    self.last_changes.append("-----max height for spire "+str((side,i))+" = " + str(new))
    
  def post_combine_regions(self,reg_id_1,reg_id_2):
    self.last_changes.append("-----region "+str(reg_id_1)+" combined with region "+str(reg_id_2))
    
  def post_rm_paths(self,reg_id,n_rm,n_orig):
    self.last_changes.append("-----region "+str(reg_id)+": "+str(n_rm)+" paths removed out of "+str(n_orig))
    
  def post_rm_killer_combos(self,side,i,list_of_combos):
    for combo in list_of_combos:
      self.last_changes.append("-----spire "+str((side,i))+": combo =/= " + format_digits(combo))
    
  # Issue #91: the names of the puzzle's change counters (see CrustPuzzle)
  # that cover everything check_tech() reads, e.g. ("n_candidate_changes",)
  # for a technique that only looks at the candidates. When check_tech() has
  # found nothing, the counters are remembered, and the check is skipped until
  # one of them moved: on the same state it would find nothing again.
  # Leave it empty for a technique that reads anything else (spire heights,
  # final regions, its own state ...): it then runs every time.
  watches = ()

  # Issue #120: a technique that only builds regions (grows, combines or
  # disconnects them, or reads the regions that are still growing) has
  # nothing left to find once every region is complete, so it is skipped
  # from then on without looking at the regions one by one.
  builds_regions = False

  # A technique that only changes candidates and digits (or killer combos,
  # which follow from the digits) has nothing left to do once every digit is
  # solved: from then on only the region building ones run (regions grow and
  # are combined or disconnected, borders are drawn), see apply().
  only_digits = False

  def check_tech(self,puzzle):
    return False

  def skipped(self,puzzle):
    # nothing left to do (see builds_regions and only_digits)
    if self.builds_regions and puzzle.all_regions_complete():
      return True
    if self.only_digits and puzzle.all_digits_solved():
      return True
    return False

  def _watched_counts(self,puzzle):
    return tuple(getattr(puzzle,name) for name in self.watches)

  def apply(self,puzzle):
    self.clear_changes()
    if self.skipped(puzzle):
      return False
    if self.watches:
      # (the puzzle itself is compared too: a technique can be run on another
      # puzzle, e.g. a trial & error copy, whose counters say nothing here)
      if self._checked_puzzle is puzzle and self._checked_counts == self._watched_counts(puzzle):
        return False
    if self.check_tech(puzzle):
      self.n_uses = self.n_uses + 1
      return True
    if self.watches:
      self._checked_puzzle = puzzle
      self._checked_counts = self._watched_counts(puzzle)
    return False
  
class OneTimeTechnique(Technique):
  def __init__(self,message,difficulty):
    super().__init__(message,difficulty)
    self.already_used = False
    
  def apply(self,puzzle):
    if self.already_used or self.skipped(puzzle):
      return False
    self.already_used = True
    if self.check_tech(puzzle):
      self.n_uses = self.n_uses + 1
      return True
    return False


