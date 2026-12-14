import pandas as pd
import pytest
from dataflow.io import load,export,sheets
from dataflow.core import merge,transform

def test_csv(tmp_path):
 p=tmp_path/'a.csv'; p.write_bytes('id;name\n001;café\n\n002;NA\n'.encode('cp1252')); d=load(p); assert d.iloc[0].tolist()==['001','café']; assert d.iloc[2,1]=='NA'; assert len(d)==3

def test_xlsx(tmp_path):
 p=tmp_path/'a.xlsx'; d=pd.DataFrame({'id':['001','002'],'value':[3,4]}); export(d,p); assert sheets(p)==['Sheet1']; assert load(p).equals(d.astype(object))

def test_merge():
 a=pd.DataFrame({'id':['001']}); b=pd.DataFrame({'name':['x']});
 with pytest.raises(ValueError): merge([('a',a),('b',b)])
 d=merge([('a',a),('b',b)],'union',True); assert list(d.columns)==['id','_source','name']; assert len(d)==2
 assert len(merge([('a',a),('b',a)]))==2

@pytest.mark.parametrize('op,kw,n',[('duplicates',{},3),('empty',{},3),('trim',{},4),('missing',{'columns':['id'],'mode':'drop'},3),('missing',{'columns':['id'],'value':'X'},4),('filter',{'column':'id','value':'001'},2),('sort',{'column':'id'},4),('rename',{'column':'id','name':'key'},4),('drop',{'columns':['id']},4),('keep',{'columns':['id']},4)])
def test_ops(op,kw,n):
 d=pd.DataFrame({'id':['001','001','','010'],'name':[' a ',' a ','','b']}); original=d.copy(); result,_=transform(d,op,**kw); assert len(result)==n; pd.testing.assert_frame_equal(d,original)
 if op=='trim': assert result.iloc[0,1]=='a'
 if op=='missing' and 'value' in kw: assert result.iloc[2,0]=='X'
 if op=='sort': assert list(result.id)==['','001','001','010']

def test_bad(tmp_path):
 p=tmp_path/'a.csv'; p.write_text('a,b\n1,2,3\n');
 with pytest.raises(ValueError): load(p)
 with pytest.raises(ValueError): load(tmp_path/'a.txt')

def test_export(tmp_path):
 p=tmp_path/'a.csv'; p.write_text('id\n001\n'); original=p.read_bytes(); d=load(p); q=tmp_path/'b.csv'; export(d,q); assert load(q).equals(d); assert p.read_bytes()==original
 with pytest.raises(FileExistsError): export(d,p)

def test_formula(tmp_path):
 from openpyxl import load_workbook
 p=tmp_path/'a.xlsx'; export(pd.DataFrame({'a':['=1+1']}),p); w=load_workbook(p); assert w.active['A2'].data_type=='s'; w.close()

def test_numeric_sort():
 d=pd.DataFrame({'x':['10','2','001']}); r,_=transform(d,'sort',column='x',numeric=True); assert list(r.x)==['001','2','10']

@pytest.mark.parametrize('target,values,expected',[('Integer',['2',3,''],[2,3,'']),('Decimal',['2.5',3,''],[2.5,3.0,'']),('Text',[2,'001',''],['2','001',''])])
def test_conversion(target,values,expected):
 d=pd.DataFrame({'value':values,'id':['001','002','003']}); r,_=transform(d,'convert',column='value',target=target); assert r.value.tolist()==expected; assert r.id.tolist()==d.id.tolist(); assert d.value.tolist()==values

@pytest.mark.parametrize('target,value',[('Integer','1.5'),('Integer','abc'),('Integer','1234567890123456'),('Decimal','1e999'),('Decimal','0.1234567890123456789'),('Integer',True)])
def test_conversion_rejected(target,value):
 d=pd.DataFrame({'x':['2',value]}); old=d.copy()
 with pytest.raises(ValueError): transform(d,'convert',column='x',target=target)
 pd.testing.assert_frame_equal(d,old)

def test_demo_pipeline(tmp_path):
 from pathlib import Path
 from openpyxl import load_workbook
 from dataflow.core import statistics
 demo=Path(__file__).resolve().parents[1]/'demo'; paths=[demo/'orders_february.xlsx',demo/'orders_january.csv']; originals=[p.read_bytes() for p in paths]; d=merge([(p.name,load(p)) for p in paths]); assert statistics(d)==(46,6,7,1)
 for op,expected in [('trim',(46,6,7,1)),('empty',(45,6,1,1)),('duplicates',(44,6,1,0))]:
  d,_=transform(d,op)
  assert statistics(d)==expected
 d,_=transform(d,'missing',columns=['Status'],value='Unknown'); assert statistics(d)==(44,6,0,0)
 for col in ('Quantity','Revenue'): d,_=transform(d,'convert',column=col,target='Integer')
 p=tmp_path/'clean.xlsx'; export(d,p); w=load_workbook(p); ws=w.active
 assert ws.freeze_panes=='A2' and ws.auto_filter.ref=='A1:F45'
 for row in list(ws.values)[1:]: assert isinstance(row[0],str) and len(row[0])==4 and isinstance(row[3],int) and isinstance(row[4],int)
 assert [r[5] for r in list(ws.values)[1:]].count('Unknown')==1
 w.close()
 assert d['Order ID'].tolist().count('0001')==1
 assert d.loc[d['Order ID']=='0003','Status'].item()=='Unknown'
 assert (d.Quantity.sum(), d.Revenue.sum())==(170,8550)
 pd.testing.assert_frame_equal(load(p),d)
 q=tmp_path/'clean.csv'; export(d,q)
 pd.testing.assert_frame_equal(load(q),d.astype(str))
 assert [p.read_bytes() for p in paths]==originals

def test_history():
 from dataflow.history import History
 h=History(2); h.record('a'); h.record('b'); h.record('c'); assert h.undo('d')=='c'; assert h.undo('c')=='b'; assert h.undo('b')=='b'; assert h.redo('b')=='c'; h.record('c'); assert not h.future

@pytest.mark.parametrize('headers',[['id','id'],['id',' '],['','name']])
def test_invalid_excel_headers(tmp_path,headers):
 from openpyxl import Workbook
 p=tmp_path/'bad.xlsx'; w=Workbook(); w.active.append(headers); w.active.append(['1','2']); w.save(p); w.close()
 with pytest.raises(ValueError): load(p)

def test_integer_with_null(tmp_path):
 from openpyxl import load_workbook
 d=pd.DataFrame({'n':['5',None]}); r,_=transform(d,'convert',column='n',target='Integer'); assert isinstance(r.n.iloc[0],int); assert r.n.iloc[1] is None
 p=tmp_path/'null.xlsx'; export(r,p); w=load_workbook(p); assert w.active['A2'].data_type=='n'; w.close()

@pytest.mark.parametrize('values,kind',[(['001','002'],'Text'),([1,2],'Int'),([1,2.5],'Decimal'),([1,'2'],'Mixed'),([None,' '],'Empty')])
def test_column_kind(values,kind):
 from dataflow.core import column_kind
 assert column_kind(pd.Series(values,dtype=object))==kind

def test_overwrite_failure_preserves_destination(tmp_path):
 p=tmp_path/'existing.xlsx'; p.write_bytes(b'original')
 with pytest.raises(ValueError,match='A2.*control character'): export(pd.DataFrame({'x':['bad\x00value']}),p,overwrite=True)
 assert p.read_bytes()==b'original'
 assert list(tmp_path.iterdir())==[p]
