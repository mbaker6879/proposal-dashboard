"""Usability review rig for the Proposal Dashboard.

Runs the real page (public/index.html) in headless Chrome against a stateful
stand-in for the Supabase functions, so no shared data is touched.

  python3 test/review_ux.py shots    screen tour + measurements at desktop and phone size
  python3 test/review_ux.py probes   behavior probes
"""
import asyncio, json, sys, os, copy
from playwright.async_api import async_playwright

ROOT = os.path.join(os.path.dirname(__file__), '..', 'public')
OUT = '/tmp/ux'
EDIT, VIEW = 'ABCDEFGHJKABCDEFGHJK', 'VVVVVVVVVVVVVVVVVVVV'
SIZES = {'desk': dict(viewport={'width': 1366, 'height': 800}),
         'phone': dict(viewport={'width': 390, 'height': 844}, has_touch=True, is_mobile=True, device_scale_factor=2),
         'phone_dark': dict(viewport={'width': 393, 'height': 760}, has_touch=True, is_mobile=True, device_scale_factor=2, color_scheme='dark')}
FONT_CSS = """@font-face{font-family:'Montserrat';font-weight:100 900;src:url(https://pd.local/_fonts/mont.ttf)}
@font-face{font-family:'Playfair Display';font-weight:400 900;src:url(https://pd.local/_fonts/pf.ttf)}"""
FONT_DIR = os.environ.get('PD_FONTS', '/tmp/fonts')


class DB:
    def __init__(s): s.rev = 0; s.recs = {}; s.files = {}

    def rpc(s, fn, a):
        role = 'edit' if a.get('p_code') == EDIT else 'view' if a.get('p_code') == VIEW else None
        if not role: return {'ok': False, 'error': 'bad_code'}
        if fn == 'pd_pull':
            return {'ok': True, 'role': role, 'demo': True, 'rev': s.rev,
                    'records': [{'i': k, 'r': v['r'], 'b': v['b']} for k, v in s.recs.items()],
                    'files': list(s.files.values())}
        if fn == 'pd_save':
            if role != 'edit': return {'ok': False, 'error': 'read_only'}
            cur = s.recs.get(a['p_id']); seen = cur['r'] if cur else 0
            if (a.get('p_base') or 0) != seen:
                return {'ok': False, 'error': 'conflict', 'r': seen, 'b': cur['b'] if cur else None}
            s.rev += 1; s.recs[a['p_id']] = {'r': s.rev, 'b': a['p_body']}
            return {'ok': True, 'rev': s.rev}
        if fn == 'pd_file_put':
            s.files[a['p_file']] = {'id': a['p_file'], 'rec': a['p_record'], 'name': a['p_name'], 'mime': a['p_mime'], 'size': a['p_size'], 'chunks': a['p_chunks']}
            s.rev += 1; return {'ok': True}
        return {'ok': True}

    def remote_edit(s, rid, fn):
        b = copy.deepcopy(s.recs[rid]['b']); fn(b); s.rev += 1; s.recs[rid] = {'r': s.rev, 'b': b}


FAST_SYNC = "(()=>{const si=window.setInterval;window.setInterval=(f,ms,...a)=>si(f,ms===8000?500:ms,...a)})()"

MEASURE = r"""
(() => {
 const touch = matchMedia('(pointer:coarse)').matches || navigator.maxTouchPoints>0;
 const vis = e => { const r=e.getBoundingClientRect(), s=getComputedStyle(e); return r.width>0&&r.height>0&&s.visibility!=='hidden'&&s.display!=='none'; };
 const inDialogOrPage = e => { const d=document.querySelector('dialog[open]'); return d ? d.contains(e) : true; };
 const name = e => (e.getAttribute('aria-label')||e.getAttribute('title')||e.textContent||e.value||e.placeholder||(e.labels&&e.labels[0]&&e.labels[0].textContent)||'').trim().replace(/\s+/g,' ').slice(0,40);
 const ctrls=[...document.querySelectorAll('a[href],button,input,select,textarea,[tabindex]:not([tabindex="-1"])')].filter(e=>vis(e)&&inDialogOrPage(e));
 const small=[], unnamed=[], tinyText=[];
 for (const e of ctrls) {
   const r=e.getBoundingClientRect(); let w=r.width,h=r.height;
   if (e.type==='checkbox'&&e.closest('label')) { const l=e.closest('label').getBoundingClientRect(); w=l.width; h=l.height; }
   if (h<44||w<24) small.push(`${e.tagName.toLowerCase()}${e.id?'#'+e.id:''} "${name(e)}" ${Math.round(w)}x${Math.round(h)}`);
   if (!name(e) && e.type!=='file') unnamed.push(`${e.tagName.toLowerCase()}${e.id?'#'+e.id:''}.${e.className}`);
   if (/^(INPUT|SELECT|TEXTAREA)$/.test(e.tagName) && parseFloat(getComputedStyle(e).fontSize)<16) tinyText.push(`${e.tagName.toLowerCase()}${e.id?'#'+e.id:''} ${getComputedStyle(e).fontSize}`);
 }
 const lum=c=>{const m=c.match(/[\d.]+/g).map(Number);const f=v=>{v/=255;return v<=.03928?v/12.92:((v+.055)/1.055)**2.4};return [.2126*f(m[0])+.7152*f(m[1])+.0722*f(m[2]), m[3]===undefined?1:m[3]]};
 const bgOf=e=>{for(let p=e;p;p=p.parentElement){const s=getComputedStyle(p);const c=s.backgroundColor;const m=c.match(/[\d.]+/g);if(m&&(m[3]===undefined||+m[3]>0.5))return c; if(p.tagName==='DIALOG')return 'rgb(255,255,255)'}return getComputedStyle(document.body).backgroundColor};
 const lowContrast=new Set();
 const walker=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);
 while(walker.nextNode()){const t=walker.currentNode;if(!t.textContent.trim())continue;const e=t.parentElement;if(!vis(e)||!inDialogOrPage(e))continue;
   const s=getComputedStyle(e); if(s.opacity==='0')continue; const [L1]=lum(s.color),[L2]=lum(bgOf(e));const ratio=(Math.max(L1,L2)+.05)/(Math.min(L1,L2)+.05);
   const size=parseFloat(s.fontSize),bold=+s.fontWeight>=700;const need=(size>=24||(size>=18.66&&bold))?3:4.5;
   if(ratio<need)lowContrast.add(`"${t.textContent.trim().slice(0,30)}" ${ratio.toFixed(2)}:1 at ${size}px`);}
 const cut=[...document.querySelectorAll('body *')].filter(e=>vis(e)&&inDialogOrPage(e)&&e.children.length===0&&e.scrollWidth>e.clientWidth+1&&['hidden','clip'].includes(getComputedStyle(e).overflowX)).map(e=>`"${e.textContent.trim().slice(0,30)}"`);
 return {touch, overflowX: document.documentElement.scrollWidth>innerWidth+1 ? document.documentElement.scrollWidth : 0,
   small:[...new Set(small)], unnamed, tinyText, lowContrast:[...lowContrast], cut, scrollH: document.documentElement.scrollHeight,
   firstRowTop: (document.querySelector('#rows tr')||{getBoundingClientRect:()=>({top:-1})}).getBoundingClientRect().top|0};
})()
"""


async def page_for(b, db, size, code=EDIT, fast=True, actor='Samantha'):
    ctx = await b.new_context(**SIZES[size])
    pg = await ctx.new_page()
    if fast: await pg.add_init_script(FAST_SYNC)
    if actor: await pg.add_init_script(f"try{{localStorage.setItem('proposalDash.actor','{actor}')}}catch(e){{}}")

    async def route(r):
        u = r.request.url
        if 'supabase.co' in u:
            fn = u.rsplit('/', 1)[1]
            await r.fulfill(status=200, content_type='application/json', body=json.dumps(db.rpc(fn, json.loads(r.request.post_data or '{}'))))
        elif u.startswith('https://pd.local/_fonts/'):
            await r.fulfill(path=os.path.join(FONT_DIR, u.rsplit('/', 1)[1]), content_type='font/ttf', headers={'access-control-allow-origin': '*'})
        elif 'fonts.googleapis.com' in u:
            await r.fulfill(status=200, content_type='text/css', body=FONT_CSS)
        elif u.startswith('https://pd.local/'):
            p = u[len('https://pd.local'):].split('#')[0].split('?')[0]
            p = '/index.html' if p == '/' else p
            ct = 'image/svg+xml' if p.endswith('.svg') else 'application/json' if p.endswith('manifest') else 'text/html'
            fp = ROOT + p
            if os.path.exists(fp): await r.fulfill(path=fp, content_type=ct)
            else: await r.fulfill(status=404, body='')
        elif 'fonts.g' in u: await r.continue_()
        else: await r.abort()
    await pg.route('**/*', route)
    await pg.goto('https://pd.local/' + ('#k=' + code if code else ''))
    await pg.wait_for_timeout(1200)
    return ctx, pg


async def shots():
    os.makedirs(OUT, exist_ok=True)
    report = {}
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        for size in SIZES:
            db = DB()
            screens = []
            async def snap(pg, name, full=False):
                await pg.wait_for_timeout(250)
                m = await pg.evaluate(MEASURE)
                await pg.screenshot(path=f'{OUT}/{size}_{len(screens)+1:02d}_{name}.png', full_page=full)
                screens.append((name, m))
            ctx, pg = await page_for(b, db, size, code=None)
            await snap(pg, 'code_screen')
            await pg.fill('#codeIn', 'WRONGWRONGWRONGWRONG'); await pg.click('#gateF button'); await pg.wait_for_timeout(400)
            await snap(pg, 'code_wrong')
            await pg.fill('#codeIn', EDIT); await pg.click('#gateF button'); await pg.wait_for_timeout(1200)
            await snap(pg, 'dashboard_top')
            await snap(pg, 'dashboard_full', full=True)
            await pg.click('[data-tile=blake]'); await snap(pg, 'tile_filter_blake')
            await pg.click('[data-tile=blake]')
            await pg.fill('#q', 'zzz'); await snap(pg, 'search_empty'); await pg.fill('#q', '')
            await pg.check('#showClosed'); await snap(pg, 'show_closed', full=True); await pg.uncheck('#showClosed')
            ids = {v['b']['well']: k for k, v in db.recs.items()}
            for well, nm in [('Antelope Ridge 30-19 3BH', 'record_received'), ('Coyote Draw 7 1H, ESP replacement', 'record_on_hold'),
                             ('Antelope Ridge 30 #1, recompletion', 'record_return'), ('Harper 22-15 Unit 5H', 'record_closed')]:
                await pg.evaluate(f"document.querySelector('[data-open=\"{ids[well]}\"]')?.click() || (()=>{{document.querySelector('#showClosed').click()}})()")
                if not await pg.evaluate("document.querySelector('#rec').open"):
                    await pg.evaluate(f"document.querySelector('[data-open=\"{ids[well]}\"]').click()")
                await snap(pg, nm)
                await pg.evaluate("document.querySelector('#rec .dh .link')?.scrollIntoView()")
                await pg.evaluate("const d=document.querySelector('#rec .db'); d && (d.scrollTop=d.scrollHeight)")
                await snap(pg, nm + '_bottom')
                await pg.click('#rec [data-close]')
                if await pg.is_checked('#showClosed'): await pg.uncheck('#showClosed')
            await pg.click('#newBtn'); await snap(pg, 'new_form')
            await pg.evaluate("const d=document.querySelector('#newD .db'); d.scrollTop=d.scrollHeight"); await snap(pg, 'new_form_bottom')
            await pg.click('#newD [data-close]')
            await ctx.close()
            ctx, pg = await page_for(b, db, size, code=VIEW)
            await snap(pg, 'view_only_dashboard')
            await pg.click('#rows tr'); await snap(pg, 'view_only_record')
            await ctx.close()
            report[size] = screens
        await b.close()
    for size, screens in report.items():
        print(f'\n===== {size} =====')
        for name, m in screens:
            flags = {k: v for k, v in m.items() if v and k in ('overflowX', 'small', 'unnamed', 'tinyText', 'lowContrast', 'cut')}
            print(f'-- {name}: firstRowTop={m["firstRowTop"]} scrollH={m["scrollH"]}')
            for k, v in flags.items(): print(f'   {k}: {v}')


async def probes():
    res = []
    def ok(name, cond, detail=''):
        res.append((name, bool(cond), detail)); print(('PASS ' if cond else 'FAIL ') + name + (f'  [{detail}]' if detail else ''))
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        for size in ('desk', 'phone'):
            print(f'\n===== {size} =====')
            db = DB()
            ctx, pg = await page_for(b, db, size)
            ok(f'{size}: seeded 8 records once', len(db.recs) == 8, str(len(db.recs)))
            # 1 idle redraws
            await pg.evaluate("window.__m=0;new MutationObserver(()=>window.__m++).observe(document.querySelector('#rows'),{childList:true,subtree:true})")
            await pg.wait_for_timeout(5000)
            ok(f'{size}: idle page not redrawn in 5 s (sync every 0.5 s)', await pg.evaluate('window.__m') == 0, f"{await pg.evaluate('window.__m')} rebuilds")
            # 2 typing in search during a remote change
            await pg.fill('#q', 'Blue')
            rid = next(k for k, v in db.recs.items() if v['b']['step'] == 1)
            db.remote_edit(rid, lambda b_: b_['notes'].append({'who': 'Blake', 't': 'x', 'text': 'remote one'}))
            await pg.wait_for_timeout(1500)
            ok(f'{size}: search text kept through a remote change', await pg.input_value('#q') == 'Blue')
            await pg.fill('#q', '')
            # 3 note typed in record while a remote change to the same record arrives
            await pg.click(f'[data-open="{rid}"]')
            await pg.click('#noteT'); await pg.keyboard.type('half typed', delay=40)
            db.remote_edit(rid, lambda b_: b_['notes'].append({'who': 'Blake', 't': 'x', 'text': 'remote two'}))
            await pg.wait_for_timeout(1500)
            ok(f'{size}: typed note kept while the record changes elsewhere', await pg.input_value('#noteT') == 'half typed')
            await pg.click('#noteB'); await pg.wait_for_timeout(600)
            notes = [n['text'] for n in db.recs[rid]['b']['notes']]
            ok(f'{size}: note saves on top of the remote change (both kept)', 'remote two' in notes and 'half typed' in notes, str(notes[-3:]))
            shown = await pg.evaluate("[...document.querySelectorAll('#rec .thread')][0].innerText")
            ok(f'{size}: dialog shows the remote note after saving', 'remote two' in shown)
            # 4 Escape with typed note
            await pg.fill('#noteT', 'unsaved words'); await pg.keyboard.press('Escape'); await pg.wait_for_timeout(300)
            still_open = await pg.evaluate("document.querySelector('#rec').open")
            if not still_open:
                await pg.click(f'[data-open="{rid}"]'); await pg.wait_for_timeout(200)
            kept = await pg.input_value('#noteT') == 'unsaved words'
            ok(f'{size}: Escape with a typed note keeps the note (asks, or restores it on reopen)', kept, 'asked' if still_open else 'closed by browser, draft restored' if kept else 'lost')
            await pg.fill('#noteT', ''); await pg.dispatch_event('#noteT', 'input'); await pg.click('#rec [data-close]'); await pg.wait_for_timeout(200)
            # 5 focus returns to row
            await pg.evaluate("""window.__log=[];const d=document.querySelector('#rec');if(!d.__h){d.__h=1;const so=d.showModal.bind(d),cl=d.close.bind(d);
              d.showModal=()=>{__log.push('show');so()};d.close=(...a)=>{__log.push('close:'+new Error().stack.split('\\n').slice(2,4).join(' / '));cl(...a)};
              d.addEventListener('close',()=>__log.push('close-event'));document.addEventListener('keydown',e=>__log.push('key:'+e.key+':'+e.target.tagName+(e.target.dataset.open||'')),true);
              window.addEventListener('popstate',()=>__log.push('popstate'))}""")
            await pg.focus(f'[data-open="{rid}"]'); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(300)
            inside = await pg.evaluate("document.querySelector('#rec').contains(document.activeElement)")
            dbg = await pg.evaluate("({open:document.querySelector('#rec').open, ae:document.activeElement.tagName+'#'+document.activeElement.id+(document.activeElement.dataset.open||''), hist:history.length, st:JSON.stringify(history.state)})")
            ok(f'{size}: record opens with focus inside', inside, str(dbg) + ('' if inside else ' LOG ' + str(await pg.evaluate('__log'))))
            tabs_out = 0
            for _ in range(40):
                await pg.keyboard.press('Tab')
                if not await pg.evaluate("document.querySelector('#rec').contains(document.activeElement)"): tabs_out += 1
            ok(f'{size}: Tab stays inside the record dialog', tabs_out == 0, f'{tabs_out} of 40 presses left it')
            await pg.click('#rec [data-close]'); await pg.wait_for_timeout(200)
            back = await pg.evaluate("document.activeElement && document.activeElement.dataset ? (document.activeElement.dataset.open || document.activeElement.tagName+'#'+document.activeElement.id+' open='+document.querySelector('#rec').open) : null")
            ok(f'{size}: focus returns to the row after closing', back == rid, str(back))
            # 6 Back button with dialog open
            await pg.click(f'[data-open="{rid}"]')
            await pg.go_back(); await pg.wait_for_timeout(500)
            url = pg.url
            ok(f'{size}: Back with a record open closes the record and stays on the site', url.startswith('https://pd.local') and not await pg.evaluate("document.querySelector('#rec').open") if url.startswith('https://pd.local') else False, url)
            if not url.startswith('https://pd.local'):
                await ctx.close(); ctx, pg = await page_for(b, db, size)
            else:
                await pg.evaluate("document.querySelectorAll('dialog[open]').forEach(d=>d.close())")
            # 7 double press on advance
            rid2 = next(k for k, v in db.recs.items() if v['b']['step'] == 0)
            await pg.click(f'[data-open="{rid2}"]')
            await pg.evaluate("const b=document.querySelector('#advB'); b.click(); b.click(); b.click();")
            await pg.wait_for_timeout(800)
            ok(f'{size}: triple press advances one step', db.recs[rid2]['b']['step'] == 1, f"step {db.recs[rid2]['b']['step']}")
            # 8 hold without note
            await pg.evaluate("document.querySelectorAll('dialog[open]').forEach(d=>d.close())")
            rid3 = next(k for k, v in db.recs.items() if v['b']['step'] in (1, 2, 3) and not v['b']['hold'])
            await pg.click(f'[data-open="{rid3}"]'); await pg.click('#holdB'); await pg.wait_for_timeout(200)
            msg = await pg.inner_text('#toast')
            ok(f'{size}: hold without a note explains what to do', 'note' in msg.lower(), msg)
            # 9 toast tap dismiss
            vis_before = await pg.evaluate("document.querySelector('#toast').classList.contains('on')")
            try: await pg.click('#toast', timeout=800, force=True)
            except Exception: pass
            await pg.wait_for_timeout(200)
            ok(f'{size}: a tap dismisses a message', vis_before and not await pg.evaluate("document.querySelector('#toast').classList.contains('on')"))
            await pg.click('#rec [data-close]')
            # 10 edit or remove a record, undo a step
            await pg.click(f'[data-open="{rid3}"]')
            txt = (await pg.inner_text('#rec')).lower()
            ok(f'{size}: a record can be edited (fix a typo or due date)', 'edit details' in txt)
            await pg.click('#editB'); await pg.fill('[name=well]', 'Renamed 1H'); await pg.click('#newSave'); await pg.wait_for_timeout(500)
            b3 = db.recs[rid3]['b']
            ok(f'{size}: edit saves and is stamped in history', b3['well'] == 'Renamed 1H' and 'Edited well' in b3['history'][-1]['what'], b3['history'][-1]['what'])
            st = b3['step']
            await pg.fill('#noteT', 'Approved by mistake'); await pg.click('#backB'); await pg.wait_for_timeout(500)
            ok(f'{size}: a step recorded by mistake can be sent back, with a note', db.recs[rid3]['b']['step'] == st - 1 and db.recs[rid3]['b']['notes'][-1]['text'] == 'Approved by mistake', f"step {st}->{db.recs[rid3]['b']['step']}")
            await pg.evaluate("document.querySelectorAll('dialog[open]').forEach(d=>d.close())")
            # 11 acting-as prompt
            ctxw, pgw = await page_for(b, db, size, actor=None)
            ok(f'{size}: a new device is asked who is using it', await pgw.evaluate("document.querySelector('#whoD').open"))
            await pgw.click('[data-who=Blake]'); await pgw.wait_for_timeout(200)
            ok(f'{size}: the chosen name is used for Acting as', await pgw.input_value('#actor') == 'Blake')
            await ctxw.close()
            # 12 conflict between two devices
            ctx2, pg2 = await page_for(b, db, size)
            rid4 = next(k for k, v in db.recs.items() if v['b']['step'] == 2)
            await pg.click(f'[data-open="{rid4}"]'); await pg2.click(f'[data-open="{rid4}"]')
            await pg.click('#advB'); await pg.wait_for_timeout(300)
            await pg2.evaluate("document.querySelector('#advB').click()"); await pg2.wait_for_timeout(500)
            ok(f'{size}: second device pressing the same step does not double advance', db.recs[rid4]['b']['step'] == 3, f"step {db.recs[rid4]['b']['step']}")
            m2 = await pg2.inner_text('#toast')
            ok(f'{size}: second device is told and shows the new step', 'moved' in m2.lower(), m2[:70])
            await ctx2.close()
            await pg.evaluate("document.querySelectorAll('dialog[open]').forEach(d=>d.close())")
            # 13 new form: discard prompt, required field focus
            await pg.click('#newBtn'); await pg.click('#newSave'); await pg.wait_for_timeout(200)
            foc = await pg.evaluate("document.activeElement && document.activeElement.name")
            ok(f'{size}: empty required field gets the cursor', foc == 'operator', str(foc))
            await pg.fill('[name=operator]', 'Test Op')
            pg.once('dialog', lambda d: asyncio.ensure_future(d.dismiss()))
            await pg.keyboard.press('Escape'); await pg.wait_for_timeout(300)
            ok(f'{size}: Escape on a filled new form asks first', await pg.evaluate("document.querySelector('#newD').open"))
            await pg.evaluate("document.querySelector('#newD').close()")
            # 14 phone keyboard type of AFE
            ok(f'{size}: AFE field brings up a number keyboard', await pg.evaluate("document.querySelector('[name=afe]').inputMode==='numeric'"))
            await ctx.close()
        await b.close()
    fails = [r for r in res if not r[1]]
    print(f'\n{len(res)-len(fails)} of {len(res)} passed')


if __name__ == '__main__':
    asyncio.run({'shots': shots, 'probes': probes}[sys.argv[1]]())
