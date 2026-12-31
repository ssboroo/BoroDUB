import sys, runpy, subprocess
from unittest.mock import patch, MagicMock
from pathlib import Path
root=Path(__file__).resolve().parents[2]
voice=runpy.run_path(str(root/'research/voice_lab/worker.py'))['run_with_recovery']
def fake():
    assert sys.argv[-1]=='cpu'
    return 'cpu'
voice.__globals__['main']=fake
with patch.object(sys, 'argv', ['worker.py','--device','cuda']), patch.object(subprocess,'run',return_value=subprocess.CompletedProcess([],1,stderr=b'CUDA out of memory')):
    assert voice()=='cpu'
with patch.object(sys, 'argv', ['worker.py','--device','cuda']), patch.object(subprocess,'run',return_value=subprocess.CompletedProcess([],1,stderr=b'bad input')):
    try: voice()
    except SystemExit as e: assert e.code==1
    else: raise AssertionError('bad input was hidden')
with patch.dict(sys.modules,{'ctranslate2':MagicMock(),'tokenizers':MagicMock()}):
    mt=runpy.run_path(str(root/'scripts/madlad_worker.py'))
    tr=mt['ctranslate2'].Translator.return_value
    tok=mt['Tokenizer'].from_file.return_value
    tok.decode.return_value='Сайн'
    tok.encode.return_value.tokens=['test']
    out=MagicMock()
    out.hypotheses=[['test']]
    tr.translate_batch.side_effect=[MemoryError(),[out],[out],[out]]
    assert mt['translate_lines'](root,'en','mn',['one','','two','three'])==['Сайн','','Сайн','Сайн']
    assert tr.translate_batch.call_args_list[1].kwargs['beam_size']==1
print('CPU retry, error propagation and translation ordering passed')
