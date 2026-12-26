"""Read-only Hisense/Loewe ServiceList 2017 satellite and 2021 terrestrial schemas."""
import re
import sqlite3

FAMILY = 'Hisense/Loewe servicelist SQLite'


def matches(names):
    return {'Service', 'Tuner'} <= names and (
        {'FavoriteList', 'FavoriteItem', 'DvbService', 'DvbSTuner'} <= names
        or {'ServiceList', 'ServiceItem', 'DigitalService'} <= names)


def read_servicelist(blob):
    from src.devices.device_import import memory_db, records, tables, channel, plain
    def index(rows, key):
        indexed = {}
        for row in rows:
            value = row[key]
            if type(value) is not int or value in indexed:
                raise ValueError('ServiceList: yinelenen veya geçersiz anahtar.')
            indexed[value] = row
        return indexed

    try:
        with memory_db(blob) as conn:
            names = tables(conn)
            old = {'FavoriteList', 'FavoriteItem', 'DvbService', 'DvbSTuner'} <= names
            new = {'ServiceList', 'ServiceItem', 'DigitalService'} <= names
            if old == new:
                raise ValueError('ServiceList: belirsiz şema.')
            version = '2017' if old else '2021'
            list_table, items_table, list_key, number_key, deleted_key = (
                ('FavoriteList', 'FavoriteItem', 'FavoriteId', 'ChannelNum', 'isDeleted')
                if old else ('ServiceList', 'ServiceItem', 'ServiceListId', 'ChannelNumber', 'ServiceItem6'))
            lists = index(records(conn, list_table), 'Pid')
            services = index(records(conn, 'Service'), 'Pid')
            digital = index(records(conn, 'DvbService' if old else 'DigitalService'), 'ServiceId')
            tuners = index(records(conn, 'Tuner'), 'TunerId')
            satellite = index(records(conn, 'DvbSTuner'), 'TunerId') if old else {}
            memberships = {}
            favorites = {}
            seen = set()
            for item in records(conn, items_table):
                lid, sid = item[list_key], item['ServiceId']
                if lid not in lists or sid not in services or (lid, sid) in seen:
                    raise ValueError('ServiceList: geçersiz/çakışan liste üyeliği.')
                seen.add((lid, sid))
                title = plain(lists[lid]['Name'])
                if title.startswith('$') or item[deleted_key]:
                    continue
                pos = item[number_key]
                if type(pos) is not int or pos <= 0:
                    raise ValueError('ServiceList: geçersiz kanal numarası.')
                if re.fullmatch(r'FAV[1-4]', title):
                    favorites.setdefault(sid, []).append({'list': title, 'position': pos})
                elif title.startswith('FAV'):
                    raise ValueError('ServiceList: bilinmeyen favori listesi.')
                elif not title or sid in memberships:
                    raise ValueError('ServiceList: belirsiz fiziksel kanal listesi.')
                else:
                    memberships[sid] = (title, pos)
            rows = []
            for sid, (title, pos) in memberships.items():
                service = services[sid]
                d = digital.get(sid)
                tuner = tuners.get(d['TunerId']) if d else None
                if tuner is None:
                    raise ValueError('ServiceList: DVB transponder referansı eksik.')
                frontend = tuner['Frontend']
                if old and frontend == 4 and d['TunerId'] in satellite:
                    detail = satellite[d['TunerId']]
                    system = 'DVB-S'
                    freq, rate = detail['Frequency'], detail['SymbolRate']
                elif new and frontend in (2, 6):
                    detail = tuner
                    system = 'DVB-T2' if frontend == 6 else 'DVB-T'
                    freq, rate = detail['Frequency'], None
                else:
                    raise ValueError('ServiceList: doğrulanmamış yayın türü.')
                if type(freq) is not int or not 30 <= freq / 1000 <= 15000:
                    raise ValueError('ServiceList: frekans alanı geçersiz.')
                media, encrypted = service['MediaType'], service['Encrypted']
                if media not in (1, 2) or encrypted not in (0, 1):
                    raise ValueError('ServiceList: medya/şifreleme türü geçersiz.')
                attrs = dict(device_program_number=pos, source_list=title,
                             delivery_system=system, frequency_mhz=freq/1000,
                             service_id=d['Sid'], original_network_id=tuner['Oid'],
                             transport_stream_id=tuner['Tid'], service_type=media,
                             encryption='scrambled' if encrypted else 'FTA',
                             favorites=favorites.get(sid, []), favorite_state='known',
                             servicelist_version=version)
                if old:
                    attrs.update(satellite=title, symbol_rate=rate,
                                 polarization_code=detail['Polarization'],
                                 modulation_code=detail['Modulation'],
                                 fec_code=detail['CodeRate'])
                # Keep only required raw fields. In particular do not expose URI,
                # BISS keys, UUIDs or private receiver metadata in channel details.
                rows.append(channel(plain(service['Name']), 'hisense-servicelist', sid,
                                    {'media_type': media, 'frontend': frontend,
                                     'frequency': freq, 'program_number': pos}, **attrs))
            rows.sort(key=lambda r: (r['attrs']['source_list'], r['attrs']['device_program_number']))
            return rows
    except (KeyError, sqlite3.DatabaseError) as exc:
        raise ValueError('ServiceList: doğrulanmış sütunlar bulunamadı.') from exc
