"""Appearance is controlled by one host, independent of voice and ranking."""
import unittest
from server import Race


class SkinTest(unittest.TestCase):
    def setUp(self):
        self.race = Race()

    def request(self, cmd='view', t=1, **values):
        return self.race.request(dict(cmd=cmd, **values), cmd == 'host', t)

    def test_select_and_restore(self):
        self.assertEqual(self.request('appearance'), {'skin':'cars'})
        before = self.request('join', name='Снег')
        self.request('mic', token=before['token'], ready=True, round=before['round'])
        self.request('host', op='skin', skin='winter')
        for s in (self.request(), self.request('host'), self.request('mic', token=before['token'])):
            self.assertEqual(s['skin'], 'winter')
            self.assertTrue(s['players'][0]['ready'])
            self.assertEqual(s['round'], before['round'])
            self.assertEqual(s['players'][0]['id'], before['me'])
        self.request('host', op='settings', gain=5, duration=40000)
        self.assertEqual(self.request('host', op='skin', skin='cars')['duration'], 40000)
        self.assertEqual(self.request()['gain'], 5)
        self.assertEqual(self.request('appearance'), {'skin':'cars'})

    def test_only_host_in_lobby(self):
        with self.assertRaises(ValueError):
            self.race.request(dict(cmd='host',op='skin',skin='winter'), False, 0)
        with self.assertRaises(ValueError):
            self.request('host', op='skin', skin='unknown')
        self.assertEqual(self.request('join', name='Юля',skin='winter')['skin'], 'cars')
        a = self.request('join', name='Даня')
        late = self.request('join', name='Лёд')
        self.request('host', op='skin', skin='winter')
        self.request('mic', token=a['token'], round=a['round'], ready=True)
        self.request('host', op='start')
        for t in (2, 4000):
            with self.assertRaises(ValueError):
                self.request('host', t, op='skin',skin='cars')
            self.assertEqual(self.request('mic', t, token=late['token'])['skin'], 'winter')
        self.assertEqual(self.request('host', 45100, op='again')['skin'], 'winter')
        self.assertEqual(self.request('host', 45101, op='reset')['skin'], 'winter')

    def test_both_skins_same_result(self):
        def finish(skin):
            self.race = Race()
            self.request('host', op='skin',skin=skin)
            players = [self.request('join',name='Игрок'+str(i)) for i in range(12)]
            def talk(i,t):
                p=players[i]
                return self.request('mic',t,token=p['token'],round=p['round'],ready=True,
                                    power=(i+1)/12,boost=i==11 and t==3500)
            for i in range(12):
                talk(i,10)
            self.request('host',20,op='start')
            for t in range(3100,38000,200):
                for i in range(12):
                    talk(i,t)
            end=self.request('view',38000)
            self.assertEqual(end['phase'],'done')
            self.assertEqual(len(end['standings']),10)
            board=talk(3,38100)['standings']
            self.assertEqual(len(board),12)
            self.assertEqual(self.request('host',38200,op='again')['skin'],skin)
            return end['winner'], end['ms'], board
        self.assertEqual(finish('cars'),finish('winter'))


if __name__ == '__main__':
    unittest.main()
