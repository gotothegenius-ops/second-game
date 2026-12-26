import unittest
from server import Race

class StartTest(unittest.TestCase):
    def setUp(self):
        self.r=Race()
        self.tokens=[self.r.request(dict(cmd='join',name=str(i)),False,0)['token'] for i in range(50)]
    def host(self,op,t):
        return self.r.request(dict(cmd='host',op=op),True,t)
    def mic(self,i,t,ready=True):
        return self.r.request(dict(cmd='mic',round=self.r.round,token=self.tokens[i],power=1,ready=ready),False,t)
    def test_partial(self):
        for i in range(50):self.mic(i,1000 if i<5 else 7000,i<42)
        s=self.host('start',7100)
        self.assertEqual((s['phase'],s['total'],s['skipped']),('count',37,13))
        self.assertTrue(self.mic(1,7200)['standby'])
        self.assertEqual(self.mic(5,7500)['lane'],0)
        self.assertFalse(self.mic(6,7600,False)['players'][0]['ready'])
        for t in range(10100,43000,200):
            self.mic(5,t)
            self.mic(1,t)
        self.assertEqual(self.host(None,43000)['winner'],'5')
        self.assertEqual(self.host('again',44000)['total'],50)
        self.assertTrue(self.mic(1,45000)['me'])
        self.assertEqual(self.host('start',45100)['total'],1)
        self.assertEqual(self.host('reset',46000)['total'],0)
        self.assertIsNone(self.mic(1,46100)['me'])
    def test_none(self):
        with self.assertRaises(ValueError):self.host('start',100)
        self.assertEqual(len(self.r.players),50)
        self.mic(49,300)
        self.assertEqual(self.host('start',301)['total'],1)
    def test_full(self):
        for i in range(50):self.mic(i,1000)
        self.assertEqual(self.host('start',1100)['total'],50)
    def test_timeout(self):
        for i in range(1,50):self.mic(i,29500)
        self.assertEqual(self.host(None,30100)['total'],49)
        self.r.request(dict(cmd='join',name='Новый'),False,30101)
        self.assertEqual(self.host('start',30102)['total'],49)
    def test_big_grid(self):
        for i in range(50,400):
            self.tokens.append(self.r.request(dict(cmd='join',name=str(i)),False,0)['token'])
        with self.assertRaises(ValueError):
            self.r.request(dict(cmd='join',name='401'),False,100)
        self.assertEqual(len({p['color'] for p in self.host(None,110)['players']}),400)
        for i in range(400):self.mic(i,1000,i<320)
        s=self.host('start',1100)
        self.assertEqual((s['total'],s['skipped']),(320,80))
        self.assertTrue(self.mic(322,1200)['standby'])
        self.assertEqual(self.mic(319,4100)['lane'],319)
        self.r.request(dict(cmd='mic',round=self.r.round,token=self.tokens[319],power=1,ready=True,boost=True),False,4200)
        self.host('pause',4500)
        self.host('resume',9500)
        self.assertEqual(self.mic(319,9500)['players'][0]['turbo'],2700)
        self.assertEqual(self.mic(319,9900)['rank'],1)
        self.assertEqual(self.host('again',10000)['total'],400)

    def test_phone_rank(self):
        for i in range(3):self.mic(i,1000)
        self.host('start',1100)
        for i in (0,1):self.mic(i,4100)
        self.assertEqual([self.mic(i,4500,False)['rank'] for i in range(3)],[1,1,3])
        self.mic(2,4500)
        self.assertEqual(self.mic(2,5100)['rank'],1)
        self.assertEqual(self.mic(0,5110,False)['rank'],2)
        self.assertEqual(self.mic(2,51000)['rank'],1)
        board=self.mic(0,51100)['standings']
        self.assertEqual([(r,n) for r,n,_,_ in board],[(1,'2'),(2,'0'),(2,'1')])
        self.assertIsNone(self.r.request(dict(cmd='mic',token=self.tokens[0],resultsRound=self.r.round),False,51200)['standings'])
        self.host('again',52000)
        self.assertIsNone(self.mic(0,52000)['standings'])
        self.assertEqual(self.mic(2,52001)['rank'],0)

if __name__=='__main__':unittest.main()
