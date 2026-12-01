"""The server's copy of the questionnaire's questions (client/acr_daily/questions.json -> server/src/questions.js): what
it checks an answer against, and the English its reporter is told (src/tvreporter.js).

    python tools/questions_js.py"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = os.path.join(ROOT, 'client', 'acr_daily', 'questions.json')
out = os.path.join(ROOT, 'server', 'src', 'questions.js')
with open(src, encoding='utf-8') as f:
    qs = json.load(f)['questions']
data = {q['id']: {'q': q['q']['en'], 'a': [a['en'] for a in q['a']]} for q in qs}
with open(out, 'w', encoding='utf-8', newline='\n') as f:
    f.write('// The questionnaire after a run (made from client/acr_daily/questions.json by tools/questions_js.py: change it\n'
            '// there): id -> {q, a: [answers]}, in English. An answer is kept as its index (src/comments.js).\n')
    f.write('export const QUESTIONS = %s;\n' % json.dumps(data, ensure_ascii=False, indent=1))
print(out, len(data))
