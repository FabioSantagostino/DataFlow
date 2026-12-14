import pandas as pd
from decimal import Decimal, InvalidOperation
import math
import re

_NUMBER = re.compile(r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?')

def _number(value):
    if pd.api.types.is_bool(value):
        raise ValueError("Boolean values cannot be converted to numbers")
    text = str(value).strip()
    if not _NUMBER.fullmatch(text):
        raise ValueError(f"Not a valid number: {value!r}")
    try:
        return Decimal(text)
    except InvalidOperation:
        raise ValueError(f"Not a valid number: {value!r}") from None

def _is_missing(value):
    return pd.isna(value) or (isinstance(value, str) and not value.strip())

def _numeric_key(series):
    keys = [None if _is_missing(v) else _number(v) for v in series]
    return pd.Series(keys, index=series.index, dtype=object)

def convert_value(value, target):
    if _is_missing(value): return value
    if target == "Text": return str(value)
    number = _number(value)
    if target == "Integer":
        if number != number.to_integral_value(): raise ValueError(f"Not an integer: {value!r}")
        if number.copy_abs() > 999999999999999: raise ValueError("Integer exceeds Excel safe precision (15 digits)")
        return int(number)
    if target == "Decimal":
        result=float(number)
        if not math.isfinite(result) or Decimal(str(result)) != number or len(number.normalize().as_tuple().digits)>15: raise ValueError("Number exceeds safe decimal precision")
        return result
    raise ValueError("Unknown target type")

def _duplicates(df):
    # Python equates True with 1 and False with 0. Keep numeric equality for 1 and 1.0.
    keys = df.copy(deep=False)
    blank, false, true = object(), object(), object()

    def key(value):
        if _is_missing(value):
            return blank
        if pd.api.types.is_bool(value):
            return true if value else false
        return value

    for name, column in df.items():
        keys[name] = pd.Series([key(v) for v in column], index=df.index, dtype=object)
    return keys.duplicated()

def statistics(df):
    return len(df),len(df.columns),int(missing(df).sum().sum()),int(_duplicates(df).sum())

def merge(items, mode='strict', source=False):
    if not items: raise ValueError('No files selected')
    frames=[]; first=list(items[0][1].columns)
    for name,df in items:
        if mode=='strict' and set(df.columns)!=set(first): raise ValueError('Column mismatch: choose union mode explicitly')
        # A missing column in a union would otherwise promote integers to floats.
        df=df.astype(object) if mode=='union' else df.copy()
        if source:
            if '_source' in df.columns: raise ValueError('Reserved column _source already exists')
            df['_source']=name
        frames.append(df)
    return pd.concat(frames,ignore_index=True,sort=False)

def missing(df):
    return df.isna() | df.apply(lambda c:c.map(_is_missing))

def transform(df, op, **kw):
    out=df.copy(); before=len(out)
    if op=='duplicates': out=out.loc[~_duplicates(out)]
    elif op=='empty': out=out.loc[~missing(out).all(axis=1)]
    elif op=='trim':
        for name, column in df.items():
            if any(isinstance(v, str) and v != v.strip() for v in column):
                out[name] = pd.Series([v.strip() if isinstance(v, str) else v for v in column],
                                      index=df.index, dtype=object)
    elif op=='missing':
        cols=kw.get('columns') or list(out.columns); mask=missing(out[cols])
        if kw.get('mode')=='drop': out=out.loc[~mask.any(axis=1)]
        else: out[cols]=out[cols].mask(mask,kw.get('value',''))
    elif op=='convert':
        col=kw['column']; out[col]=pd.Series([convert_value(v,kw['target']) for v in out[col]],index=out.index,dtype=object)
    elif op=='rename':
        name=kw['name']; col=kw['column']
        if not name.strip() or (name in out.columns and name!=col): raise ValueError('Invalid or duplicate column name')
        out=out.rename(columns={col:name})
    elif op=='drop': out=out.drop(columns=kw['columns'])
    elif op=='keep': out=out.loc[:,kw['columns']]
    elif op=='sort':
        col=kw['column']; key=_numeric_key if kw.get('numeric') else (lambda s:s.astype('string'))
        out=out.sort_values(col,ascending=kw.get('ascending',True),key=key,kind='stable')
    elif op=='filter':
        s=out[kw['column']].astype('string'); val=kw['value']; mask=s.str.contains(val,regex=False,na=False) if kw.get('contains') else s.eq(val).fillna(False); out=out.loc[mask]
    else: raise ValueError('Unknown operation')
    if not len(out.columns): raise ValueError('At least one column must remain')
    messages={
        'duplicates': f'Removed {before-len(out):,} duplicate row(s).',
        'empty': f'Removed {before-len(out):,} empty row(s).',
        'trim': 'Trimmed surrounding whitespace in text cells.',
        'missing': f'Handled missing values in {", ".join(map(str,kw.get("columns",[])))} ({before-len(out):,} rows removed).',
        'rename': f'Renamed {kw.get("column")} to {kw.get("name")}.',
        'drop': f'Removed {df.shape[1]-out.shape[1]} column(s).',
        'keep': f'Kept {out.shape[1]} column(s).',
        'sort': f'Sorted rows by {kw.get("column")}.',
        'filter': f'Filtered by {kw.get("column")} — {len(out):,} rows remain.',
        'convert': f'Converted {kw.get("column")} to {kw.get("target")}.',
    }
    return out.reset_index(drop=True),messages[op]


def column_kind(series):
    """Describe actual nonblank cell types without coercing identifiers."""
    from numbers import Integral, Real
    from datetime import date
    kinds = set()
    for value in series:
        if _is_missing(value):
            continue
        if isinstance(value, bool): kind = 'Bool'
        elif isinstance(value, Integral): kind = 'Int'
        elif isinstance(value, Real): kind = 'Decimal'
        elif isinstance(value, str): kind = 'Text'
        elif isinstance(value, date): kind = 'Date'
        else: kind = 'Other'
        kinds.add(kind)
    if not kinds: return 'Empty'
    if kinds <= {'Int', 'Decimal'}: return 'Decimal' if 'Decimal' in kinds else 'Int'
    return next(iter(kinds)) if len(kinds) == 1 else 'Mixed'
