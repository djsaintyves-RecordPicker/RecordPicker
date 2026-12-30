from unittest import TestCase
import json
from apple_rollout import APPS, PLATFORMS, new_platforms, parse

class ReleaseTests(TestCase):
    def listing(self, key, platform, version, offer='Obtenir'):
        identifier,bundle,_=APPS[key]
        payload={'intent':{'storefront':'fr','id':identifier},'data':{
          'appPlatforms':['phone','mac'],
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
