from unittest import TestCase
import json
from apple_rollout import APPS, PLATFORMS, new_platforms, parse

class ReleaseTests(TestCase):
    def listing(self, key, platform, version, offer='Obtenir'):
        identifier,bundle,_=APPS[key]
        payload={'intent':{'storefront':'fr','id':identifier},'data':{
          'appPlatforms':['phone','pad','mac'],
          'webNavigation':{'platforms':[{'isActive':True,'action':{'title':platform}}]},
          'lockup':{'offerDisplayProperties':{'adamId':identifier,'bundleId':bundle,'titles':{'standard':offer}}},
          'shelfMapping':{'mostRecentVersion':{'items':[{'primarySubtitle':'Version '+version}]}}}}
        return '<script id="serialized-server-data">'+json.dumps({'data':[payload]})+'</script>'

    def test_only_confirmed_platforms_once(self):
        for key,(_,_,target) in APPS.items():
            for first,second in [PLATFORMS,PLATFORMS[::-1]]:
                version=parse(self.listing(key,first,target),key,first)
                live=new_platforms(key,[],{first:version,second:'1.0.0'})
                self.assertEqual(live,[first])
                self.assertEqual(new_platforms(key,live,{}),live)
                self.assertEqual(new_platforms(key,live,{second:target}),list(PLATFORMS))
                self.assertEqual(new_platforms(key,[],{first:target+'0'}),[])

    def test_no_misidentification(self):
        listing=self.listing('meal-picker','Mac','1.1')
        for raw,key,platform in [(listing,'book-picker','Mac'),(listing,'meal-picker','iPhone'),
                 ('','meal-picker','Mac'),(listing.replace('Obtenir','Précommander'),'meal-picker','Mac')]:
            with self.assertRaises(ValueError):parse(raw,key,platform)

class BookRelease(TestCase):
    def test_book_copy_and_staged_publication(self):
        from apple_rollout import COPY, book_notes, book_notice
        from unittest.mock import patch
        notes={locale:'JSON CSV ISBN '+('text & ' * 18) for locale in COPY}
        with self.assertRaises(ValueError):
            book_notes(json.dumps(dict(notes, **{'fr-CA':'different '+notes['fr-FR']})))
        with self.assertRaises(ValueError):
            book_notes(json.dumps({}))
        with patch.dict('os.environ',{'BOOK_PICKER_11_COPY':json.dumps(notes)}):
            for card in (False,True):
                page='head'
                for platforms in ('Mac','iPhone · iPad · Mac','iPhone · iPad · Mac'):
                    page=book_notice(page,'head','fr-FR',platforms,card)
                    self.assertEqual(page.count('data-bp11'),1)
                    self.assertIn('1.1 · '+platforms,page)
                    self.assertIn('text &amp;',page)

class Record36Tests(TestCase):
    def test_build_approval_and_publication_are_independent(self):
        import record_36 as rp
        import base64, gzip
        from apple_rollout import COPY
        notes={l:['Example copy number '+k for k in rp.IDS] for l in COPY}
        data={'version':'3.6','app':'6780422305','notes':notes,'approved':{}}
        encode=lambda:base64.b64encode(gzip.compress(json.dumps(data).encode())).decode()
        raw='<div id="rp-35">existing</div><div id="rp-guide"></div>'
        live={'iPhone':'3.6','Mac':'3.5'}
        self.assertEqual(rp.confirmed(rp.unpack(encode(),COPY),{},live),{})
        approval={'tier':'Pro','version':'3.6','build':'999'}
        data['approved']={'25':{'iPhone':approval,'Mac':approval},'30':{'Mac':approval}}
        pack=rp.unpack(encode(),COPY)
        for version in ('3.5','3.60','3.6.1',None):
            self.assertFalse(rp.confirmed(pack,{},dict(iPhone=version)))
        first=rp.confirmed(pack,{},live)
        self.assertEqual(first,{'25':{'iPhone':'Pro'}})
        page=rp.render(raw,notes['fr-FR'],first)
        self.assertNotIn('iPad',page)
        self.assertNotIn('Mac',page)
        self.assertNotIn('number 30',page)
        both=rp.confirmed(pack,first,{'Mac':'3.6'})
        self.assertEqual(both['25'],{'iPhone':'Pro','Mac':'Pro'})
        full=rp.render(page,notes['fr-FR'],both)
        self.assertEqual(full,rp.render(full,notes['fr-FR'],both))
        self.assertIn('existing',full)
        self.assertEqual(full.count('data-rp36-use'),2)
        del notes['fr-FR']
        with self.assertRaises(ValueError):rp.unpack(encode(),COPY)

class DeviceReviews(TestCase):
    def test_separate_releases(self):
        from contextlib import redirect_stdout
        from io import StringIO
        output=redirect_stdout(StringIO())
        output.__enter__()
        self.addCleanup(output.__exit__,None,None,None)
        from apple_rollout import verified_release
        for key in ('meal-picker','book-picker'):
            version=APPS[key][2]
            count=24 if key=='meal-picker' else 20
            devices={}
            def verify(phone=version, mac=version):
                return verified_release(key,{'iPhone':phone,'Mac':mac},json.dumps(
                    dict(app=key,schema=1,devices=devices)))
            approved=dict(version=version,build='335',reviewed=list(range(1,count+1)))
            self.assertEqual(verified_release(key,{},None),{})
            self.assertEqual(verify(),{})
            devices['iPhone']=approved
            devices['iPad']=dict(approved,build='13')
            devices['Mac']=dict(approved,reviewed=list(range(1,20)))
            self.assertEqual(verify(),{})
            devices['Mac']=approved
            self.assertEqual(verify(),{'Mac':version})
            devices['iPad']=approved
            self.assertEqual(verify('1.0','1.3'),{})
            self.assertEqual(verify(version,None),{'iPhone':version})
            self.assertEqual(verify(),{'iPhone':version,'Mac':version})

    def test_catalogue_and_import_are_independent(self):
        import apple_rollout as ar
        from unittest.mock import patch
        from contextlib import redirect_stdout
        from io import StringIO
        app='meal-picker'
        notes={l:s+'\n\nInstagram '+'test '*25 for l,s in ar.MEAL_CATALOGUE.items()}
        devices={}
        approved=dict(version='1.2',build='335',reviewed=list(range(1,25)))
        state={}
        with patch.object(ar,'apply') as render, redirect_stdout(StringIO()):
            def step(phone,mac):
                env=dict(MEAL12_COPY=json.dumps(notes),MEAL12_DEV=json.dumps(dict(app=app,schema=1,devices=devices)))
                with patch.dict(ar.os.environ,env):
                    ar.rollout_meal(dict(state),state,dict(iPhone=phone,Mac=mac))
            step('1.1','1.3')
            render.assert_not_called()
            step('1.2','1.0.3')
            render.assert_called_once_with(app,['iPhone'],[])
            devices.update(iPhone=approved,iPad=approved,Mac=dict(approved,build='334'))
            step('1.2','1.2')
            render.assert_called_with(app,['iPhone','Mac'],['iPhone'])
            devices['Mac']=approved
            step(None,'1.2')
            render.assert_called_with(app,['iPhone','Mac'],['iPhone','Mac'])
            step('1.2','1.2')
            self.assertEqual(render.call_count,3)

class Record35GuideTests(TestCase):
    def test_rights_and_local_photos(self):
        from apple_rollout import COPY, card_path, record_35_access
        for locale in COPY:
            with self.subTest(locale=locale):
                path=card_path(locale).parent.parent/'record-picker/guides/index.html'
                original=path.read_text()
                if 'data-live-rp35' in original:
                    continue
                page=record_35_access(original,locale)
                self.assertEqual(page,record_35_access(page,locale))
                self.assertEqual(original.count('</p>'),page.count('</p>'))
                self.assertEqual(original.count('<h3>'),page.count('<h3>'))
                self.assertNotIn('Pro · ',page.split('id="rp-journey"')[1].split('</details>')[0])
                self.assertIn('<strong>Mac · iPad · ',page.split('id="rp-catalogue"')[1].split('</details>')[0])
                group=page.split('id="rp-pressing"')[1].split('</details>')[0]
                self.assertNotIn('<p>Pro · ',group)
                self.assertTrue(group.split('<p>')[-1].startswith('<strong>'))
                photo=group.split('<p>')[-2]
                for side in 'AB':
                    self.assertIn(side,photo)
                if locale.startswith(('fr-','en-')):
                    self.assertIn('Free',photo)
                else:
                    self.assertNotIn('Pro',photo)
