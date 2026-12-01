import unittest
from minput import project,ZERO
class Tests(unittest.TestCase):
 def test_mixed(self):
  for i in range(101):
   for j in range(101):
    self.assertEqual(project((i,j,0,0),2,True),(0,0,i,j));self.assertEqual(project((i,j,30,70),4,True),(i,j,30,70));self.assertEqual(project((i,j,30,70),2,False),(0,0,30,70));self.assertLessEqual(max(project((i,j,80,90),2,True)),100)
  self.assertEqual(project((60,80,30,10),2,True),(0,0,72,82));self.assertEqual(project(ZERO,2,True),ZERO)
