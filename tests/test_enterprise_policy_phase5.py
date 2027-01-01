"""Synthetic isolated policy contract; not proof of authentication or hosted tenancy."""
import unittest
from experiments.rbac_policy import Principal,Resource,allowed
class TestPilotPolicy(unittest.TestCase):
 def setUp(self):
  self.board=Resource('test-organization-a','analyst-a',frozenset({'viewer-a','manager-a'}));self.analyst=Principal('test-organization-a','analyst-a',frozenset({'analyst'}));self.viewer=Principal('test-organization-a','viewer-a',frozenset({'viewer'}));self.manager=Principal('test-organization-a','manager-a',frozenset({'manager'}));self.admin=Principal('test-organization-a','admin-a',frozenset({'organization_admin'}));self.other=Principal('test-organization-b','analyst-a',frozenset({'analyst','organization_admin'}))
 def test_unauthenticated_unknown_actions_and_invalid_roles_deny(self):
  for action in ['read_board','edit_board','export_board','share_board','delete_board','manage_members','read_aggregate','unknown']:
   self.assertFalse(allowed(None,action,self.board));self.assertFalse(allowed(self.other,action,self.board));self.assertFalse(allowed(Principal('test-organization-a','analyst-a',frozenset({'owner'})),action,self.board))
  self.assertFalse(allowed(self.analyst,'unknown',self.board))
 def test_same_tenant_owner_edit_and_viewer_read_only(self):
  for action in ['read_aggregate','create_board','read_board','export_board','edit_board','share_board','delete_board']:self.assertTrue(allowed(self.analyst,action,self.board))
  self.assertTrue(allowed(self.viewer,'read_aggregate',self.board));self.assertTrue(allowed(self.viewer,'read_board',self.board))
  for action in ['create_board','export_board','edit_board','delete_board','share_board','manage_members']:self.assertFalse(allowed(self.viewer,action,self.board))
 def test_shared_manager_can_export_but_not_inherit_edit(self):
  self.assertTrue(allowed(self.manager,'read_board',self.board));self.assertTrue(allowed(self.manager,'export_board',self.board));self.assertFalse(allowed(self.manager,'edit_board',self.board));self.assertFalse(allowed(self.manager,'share_board',self.board))
  hidden=Resource('test-organization-a','other-owner');self.assertFalse(allowed(self.manager,'read_board',hidden));self.assertFalse(allowed(self.manager,'export_board',hidden))
 def test_admin_membership_is_not_implicit_data_access(self):
  self.assertTrue(allowed(self.admin,'manage_members',self.board));self.assertFalse(allowed(self.admin,'read_board',self.board));self.assertFalse(allowed(self.admin,'export_board',self.board));self.assertFalse(allowed(self.analyst,'manage_members',self.board))
