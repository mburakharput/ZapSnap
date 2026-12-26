"""Read-only CMDB analog cable layouts (Grundig and ChangHong samples)."""
FAMILY='CMDB analog cable'
# File size, program list capacity, bitmap start/size, record start/size,
# name offset/length, verified frequency field.
LAYOUTS={3148:(101,102,13,116,30,16,8,True,'Grundig'),
         13092:(256,257,32,289,50,15,28,False,'ChangHong')}


def structure(blob):
    item=LAYOUTS.get(len(blob))
    if item is None or blob[-2:]!=b'\xaa\0' or blob[0] not in (0,1):
        raise ValueError('CMDB analog imza/boyut doğrulanmadı.')
    cap,bm,bml,start,size,no,nl,freq,variant=item
    active={i for i in range(cap) if blob[bm+i//8]&(1<<(i%8))}
    seq=list(blob[1:1+len(active)])
    padding=blob[start+cap*size:-2]
    if set(seq)!=active or len(seq)!=len(active) or padding!=(b"\0" if variant=="ChangHong" else b""):
        raise ValueError('CMDB analog sıra/bitmap yapısı geçersiz.')
    if any(b not in (0,0xfd,0xff) for b in blob[1+len(active):1+cap]):
        raise ValueError('CMDB analog sıra dolgu alanı geçersiz.')
    return item,active,{slot:i+1 for i,slot in enumerate(seq)}


def matches(blob):
    try:
        structure(blob)
        return True
    except ValueError:
        return False


def read_cmdb(blob):
    from src.devices.device_import import channel
    (cap,bm,bml,start,size,no,nl,frequency,variant),active,positions=structure(blob)
    rows=[]
    for slot in sorted(active):
        r=blob[start+slot*size:start+(slot+1)*size]
        raw=r[no:no+nl].split(b'\0',1)[0].rstrip(b' ')
        name=raw.decode('cp1252',errors='replace').strip()
        pos=positions[slot]
        attrs=dict(device_program_number=pos,source_list=variant+':analog-cable',delivery_system='analog-cable')
        if frequency:
            f=int.from_bytes(r[:2],'little')/20
            if not 30<=f<=1000:raise ValueError('CMDB analog frekans alanı geçersiz.')
            attrs['frequency_mhz']=f
        if not name:
            name=f'(Adsız servis #{pos})';attrs['name_missing']=True
        rows.append(channel(name,'cmdb-analog',slot,{'encoded_name':raw,'slot':slot},**attrs))
    return rows
