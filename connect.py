# Rebuild the static client and the scoring key for PHP from the same source.
from pathlib import Path
import json
from methods import BANK, SCALES, TITLES, MAX
root=Path(__file__).resolve().parent
def source(name):return (root/name).read_text('utf8')
scoring='def mean(xs):return sum(xs)/len(xs)\nBANK='+repr(BANK)+'\nTITLES='+source('methods.py').split('TITLES=',1)[1]
client=source('client.py')
bundle=scoring+'\n'+source('profile_text.py')+'\n'+client.replace('def progress():',source('timing.py')+'\ndef progress():').replace('# SUBMISSION',source('submission.py'))
(root/'survey.py').write_text(bundle,encoding='utf8')
(root/'scales.json').write_text(json.dumps(dict(scales=SCALES,titles=TITLES,maximum=MAX,questions=BANK),ensure_ascii=False),encoding='utf8')
