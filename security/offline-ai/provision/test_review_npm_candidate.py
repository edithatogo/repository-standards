import unittest
from copy import deepcopy
from review_npm_candidate import review_delta


def lock(version='1.0.0'):
    return {'lockfileVersion': 3, 'packages': {'': {'dependencies': {'promptfoo':'0.125.1'}}, 'node_modules/a': {'version': version, 'resolved': f'https://registry.npmjs.org/a/-/a-{version}.tgz', 'integrity': 'sha512-'+'A'*86+'==', 'license':'MIT', 'dependencies':{'b':'^1.0.0'}}}}


class ReviewTests(unittest.TestCase):
    def test_changed_release_is_bound_to_registry_and_unchanged_identity_retained(self):
        old,new=lock(),lock('1.0.1')
        e=new['packages']['node_modules/a']
        meta={'name':'a','version':e['version'],'dist':{'tarball':e['resolved'],'integrity':e['integrity']},'license':'MIT','dependencies':{'b':'^1.0.0'}}
        got=review_delta(old,new,{'a':'1.0.1'},lambda name,version: meta)
        self.assertEqual(got['changed_releases'][0]['version'],'1.0.1')
        self.assertEqual(got['retained_releases'],0)
        self.assertFalse(got['reviewed'])

    def test_scope_and_metadata_mismatch_hold(self):
        old,new=lock(),lock('1.0.1')
        e=new['packages']['node_modules/a']
        meta={'name':'a','version':e['version'],'dist':{'tarball':e['resolved'],'integrity':e['integrity']},'license':'MIT','dependencies':{'b':'^1.0.0'}}
        for targets, m in [({'a':'1.0.2'},meta),({'a':'1.0.1'},dict(meta,license='GPL-3.0')),({'a':'1.0.1'},dict(meta,dist={})),({'a':'1.0.1'},dict(meta,dependencies={}))]:
            with self.subTest(targets=targets,m=m),self.assertRaises(ValueError):
                review_delta(old,new,targets,lambda *_: m)
        drift=deepcopy(old);drift['packages']['node_modules/a']['license']='GPL-3.0'
        with self.assertRaises(ValueError):
            review_delta(old,drift,{'a':'1.0.0'},lambda *_: meta)

    def test_scope_requires_all_target_names_and_no_wrong_versions(self):
        with self.assertRaises(ValueError):
            review_delta(lock(),lock(),{'missing':'1.0.0'},lambda *_: None)
        new=lock();new['packages']['node_modules/extra/node_modules/a']=lock('1.0.1')['packages']['node_modules/a']
        with self.assertRaises(ValueError):
            review_delta(lock(),new,{'a':'1.0.1'},lambda *_: None)

if __name__=='__main__': unittest.main()
