

def format_digits(d):
  """Format a digit or a collection of digits for output, e.g. [6,7] instead of (np.int32(6), np.int32(7))."""
  if isinstance(d, (set, frozenset)):
    d = sorted(d)
  if isinstance(d, (list, tuple)):
    return "[" + ",".join(str(int(x)) for x in d) + "]"
  return str(int(d))


class Technique:
  def __init__(self,message,difficulty):
    self.difficulty = difficulty
    self.message = message
    self.n_uses = 0
    self.last_changes = []
    
  def msg(self,verbose=True):
    print("#"+str(self.difficulty)+"# "+self.message,flush=True)
    if verbose:
      for item in self.last_changes:
        print(item,flush=True)
    
  def clear_changes(self):
    self.last_changes = []
    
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
    
  def check_tech(self,puzzle):
    return False
  
  def apply(self,puzzle):
    self.clear_changes()
    if self.check_tech(puzzle):
      self.n_uses = self.n_uses + 1
      return True
    return False
  
class OneTimeTechnique(Technique):
  def __init__(self,message,difficulty):
    super().__init__(message,difficulty)
    self.already_used = False
    
  def apply(self,puzzle):
    if self.already_used:
      return False
    self.already_used = True
    if self.check_tech(puzzle):
      self.n_uses = self.n_uses + 1
      return True
    return False


