"""Read-only Grundig My_Channellist CONFIG XML, verified DVB-S/C and analog C."""
FAMILY='Grundig CONFIG XML'


def matches(root):
    return root.tag=='CONFIG' and root.get('Source') in ('Satellite','Cable','Air') and bool(root.get('TV_Model')) and root.find('Digital') is not None


def integer(node,key,lo=0,hi=65535):
    try:
        value=int(node.attrib[key])
    except (KeyError,ValueError) as exc:
        raise ValueError('Grundig CONFIG sayısal alan eksik/geçersiz.') from exc
    if not lo<=value<=hi:
        raise ValueError('Grundig CONFIG alan sınırı aşıldı.')
    return value


def read_config(root):
    from src.devices.device_import import channel
    if not matches(root):
        raise ValueError('Grundig CONFIG imzası bulunamadı.')
    digital=root.findall('Digital');analog=root.findall('Analog')
    if len(digital)!=1 or len(analog)>1 or any(x.tag not in ('Digital','Analog') for x in root):
        raise ValueError('Grundig CONFIG kaynak yapısı geçersiz.')
    rows=[]
    expected={'Satellite':'DVBS','Cable':'DVBC','Air':'DVBT'}[root.get('Source')]
    d=digital[0]
    if d.get('type')!=expected:
        raise ValueError('Grundig CONFIG yayın türü uyuşmuyor.')

    def common(s,source):
        pos=integer(s,'num',1,65535)
        name=(s.get('name') or '').strip()
        attrs=dict(device_program_number=pos,source_list=source,delivery_system=source,
                   favorites=[{'list':f'FAV{i}','position':p} for i in range(1,5) if (p:=integer(s,f'f{i}'))>0],
                   favorite_state='known',locked=bool(integer(s,'lck',0,1)),skipped=bool(integer(s,'skp',0,1)))
        if not name:
            name=f'(Adsız servis #{pos})';attrs['name_missing']=True
        if len(rows)>=50_000:
            raise ValueError('Grundig CONFIG kanal sınırı aşıldı.')
        return name,attrs

    if expected=='DVBT' and d.find('channels') is not None and len(d.find('channels')):
        raise ValueError('Grundig CONFIG karasal kanal şeması henüz doğrulanmadı.')
    for net in d.findall('./channels/network'):
        for mux in net.findall('mux'):
            freq=integer(mux,'frq',1,30_000_000)/(1 if expected=='DVBS' else 1000)
            if not 30<=freq<=30000:
                raise ValueError('Grundig CONFIG frekansı geçersiz.')
            rate=integer(mux,'sym',1,100_000)
            pol=integer(mux,'pol',0,1)
            onid=integer(mux,'onid');tsid=integer(mux,'tsid')
            for s in mux.findall('service'):
                if integer(s,'del',0,1):
                    continue
                name,attrs=common(s,'DVB-'+expected[-1])
                attrs.update(frequency_mhz=freq,symbol_rate=rate,service_id=integer(s,'sid'),
                             original_network_id=onid,transport_stream_id=tsid,service_type=integer(s,'typ',0,255),
                             encryption='scrambled' if integer(s,'ca',0,1) else 'FTA',
                             hidden=not bool(integer(s,'vis',0,1)),provider=net.get('nwname',''))
                if expected=='DVBS':
                    attrs.update(polarization='VH'[pol],satellite_index=integer(mux,'satid'))
                rows.append(channel(name,'grundig-config',len(rows)+1,{'program_number':attrs['device_program_number']},**attrs))
    if analog:
        a=analog[0]
        if a.get('type')!=expected+'_ANALOG':
            raise ValueError('Grundig CONFIG analog yayın türü uyuşmuyor.')
        for s in a.findall('./channels/service'):
            if expected!='DVBC':
                raise ValueError('Grundig CONFIG analog şema doğrulanmadı.')
            name,attrs=common(s,'analog-cable')
            attrs.update(frequency_mhz=integer(s,'frq',600,20_000)/20,hidden=bool(integer(s,'hid',0,1)))
            rows.append(channel(name,'grundig-config',len(rows)+1,{'program_number':attrs['device_program_number']},**attrs))
    # Prevent quietly dropping services outside the verified hierarchy.
    all_services=root.findall('.//service')
    recognized=d.findall('./channels/network/mux/service')+(analog[0].findall('./channels/service') if analog else [])
    if len(all_services)!=len(recognized):
        raise ValueError('Grundig CONFIG doğrulanmamış hizmet düzeni.')
    return rows
