# 收納小達人 Ordena el Armario：分享成績鈕＋ ?ref=share 記號測試（假 Firebase 記錄 visits／plays 寫入）
# 用法：python3 tests/test_share.py
import sys, os, json, re
from playwright.sync_api import sync_playwright
import common
from common import *

R = Runner()
URL = 'https://wangchiapin.github.io/Ordena-el-Armario/?ref=share'
_src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'test_game.py'), encoding='utf-8').read()
FAKE_FB = re.search(r'FAKE_FB = r"""(.*?)"""', _src, re.S).group(1)   # 排行榜用的舊版 Firebase 替身，沿用收納測試的

def route(r):
    u = r.request.url
    if u.startswith('file:'): return r.continue_()
    if 'gstatic.com/firebasejs' in u:
        if 'compat' in u: return r.fulfill(status=200, content_type='application/javascript', body=FAKE_FB if 'firebase-app-compat' in u else '')
        body = common.APP if 'firebase-app' in u else common.FS if 'firestore' in u else common.AUTH if 'auth' in u else ''
        return r.fulfill(status=200, content_type='application/javascript', body=body)
    r.abort()
common.route = route

def stubs(share='ok', clip='ok', name='Ana'):
    s = "window.confirm=()=>true;window.__shared=[];window.__copied=[];"
    if name is not None: s += "try{localStorage.setItem('ordena_name',%s)}catch(e){}" % json.dumps(name)
    if share == 'none': s += "try{Object.defineProperty(navigator,'share',{value:undefined,configurable:true});}catch(e){}"
    else:
        body = "window.__shared.push(d);"
        if share == 'abort': body += "const e=new Error('x');e.name='AbortError';throw e;"
        if share == 'hang': body += "await new Promise(r=>setTimeout(r,600));"
        s += "navigator.share=async d=>{%s};" % body
    s += "document.execCommand=()=>%s;" % ('false' if clip == 'fail' else 'true')
    s += "try{Object.defineProperty(navigator,'clipboard',{value:{writeText:async t=>{%s}},configurable:true});}catch(e){}" % ("throw new Error('no')" if clip == 'fail' else "window.__copied.push(t)")
    return s

def page(p, settings=None, query='', share='ok', clip='ok', name='Ana', wait=1500):
    return open_page(p, query=query, settings=settings, wait=wait, extra_init=stubs(share, clip, name), width=1000, height=800)

# 完整玩一局要靠畫面操作（遊戲變數包在裡面、外面碰不到），照收納測試的 play_full 做
ABS = ['左上角', '正上方', '右上角', '左邊', '正中間', '右邊', '左下角', '正下方', '右下角']
DIRS = {'上面': (-1, 0), '下面': (1, 0), '左邊': (0, -1), '右邊': (0, 1)}
_helpers = _src[_src.index('def last_spoken'):_src.index('with sync_playwright()')]
exec(_helpers)
def to_result(pg, errors=2):
    pg.click('#startBtn'); pg.wait_for_timeout(500)
    play_full(pg, mistakes=errors); pg.wait_for_timeout(600)
    return pg.inner_text('#finalTime').strip(), int(pg.inner_text('#finalErrors'))

def txt(pg, sel): return ' '.join(pg.inner_text(sel).split())
def ops(pg): return pg.evaluate("window.__ops||[]")

base = {'v': 1, 'script': 'trad', 'lang': 'es', 'phon': 'pinyin', 'rate': 'normal'}
with sync_playwright() as p:
    print('結算畫面的分享鈕')
    b, pg, errs = page(p, settings=base)
    tm, er = to_result(pg)
    R.check(pg.is_visible('#shareBtn'), '玩完：顯示分享鈕')
    order = pg.evaluate("[...document.querySelectorAll('#endOverlay button')].map(b=>b.id)")
    R.check(order.index('shareBtn') < order.index('endRankBtn') < order.index('restartBtn') and order.index('shareBtn') > order.index('saveBtn'), '分享鈕在「再玩一次」那排的正上方 %s' % order)
    R.check(txt(pg, '#shareBtn') == 'Compartir resultado', '西文文字：%s' % txt(pg, '#shareBtn'))
    st = pg.evaluate("(()=>{const e=document.getElementById('shareBtn'),c=getComputedStyle(e);return [c.backgroundColor,parseFloat(c.borderTopWidth),e.className]})()")
    R.check(st[0] == 'rgb(255, 255, 255)' and st[1] >= 1, '空心外框樣式（白底有框）%s' % st)
    R.check('btn-restart' not in st[2], '沒有用 .btn-restart')
    pg.click('#shareBtn'); pg.wait_for_timeout(200)
    sh = pg.evaluate("window.__shared")
    R.check(len(sh) == 1, '呼叫系統分享選單一次')
    R.check(sh and sh[0]['url'] == URL, '連結＝公開頁＋?ref=share：%s' % (sh and sh[0]['url']))
    R.check(sh and 'Ana' in sh[0]['text'] and tm in sh[0]['text'] and ('%d errores' % er) in sh[0]['text'] and 'Ordena el Armario' in sh[0]['text'], '西文句子含暱稱、時間、錯誤數、遊戲名：%s' % (sh and sh[0]['text']))
    R.check(not errs, '沒有網頁錯誤 %s' % errs)
    b.close()

    print('語言／字體跟著設定')
    b, pg, errs = page(p, settings=dict(base, script='simp', lang='zh'), name=None)
    tm, er = to_result(pg, 0)
    R.check(txt(pg, '#shareBtn') == '分享成绩', '简体＋純中文：「分享成绩」：%s' % txt(pg, '#shareBtn'))
    pg.click('#shareBtn'); pg.wait_for_timeout(200)
    sh = pg.evaluate("window.__shared")
    R.check(sh and sh[0]['text'] == '我在「收纳小达人」用 %s 完成，全部答对，你能超越我吗？' % tm, '简体句子（沒暱稱用「我」、0 錯）：%s' % (sh and sh[0]['text']))
    b.close()
    b, pg, errs = page(p, settings=dict(base, script='trad', lang='zh'))
    tm, er = to_result(pg, 3)
    pg.click('#shareBtn'); pg.wait_for_timeout(200)
    sh = pg.evaluate("window.__shared")
    R.check(sh and sh[0]['text'] == 'Ana在「收納小達人」用 %s 完成，錯 %d 次，你能超越我嗎？' % (tm, er), '繁體句子帶暱稱：%s' % (sh and sh[0]['text']))
    b.close()
    b, pg, errs = page(p, settings=dict(base, lang='en'), name='Bo')
    tm, er = to_result(pg, 1)
    R.check(txt(pg, '#shareBtn') == 'Share result', '英文介面：Share result')
    pg.click('#shareBtn'); pg.wait_for_timeout(200)
    sh = pg.evaluate("window.__shared")
    R.check(sh and sh[0]['text'].startswith('Bo finished') and '1 mistake' in sh[0]['text'] and 'Can you beat me' in sh[0]['text'], '英文句子帶暱稱：%s' % (sh and sh[0]['text']))
    b.close()

    b, pg, errs = page(p, settings=base)
    tm, er = to_result(pg, 0)
    pg.click('#shareBtn'); pg.wait_for_timeout(200)
    sh = pg.evaluate("window.__shared")
    R.check(sh and 'en %s sin errores' % tm in sh[0]['text'], '西文 0 錯：「sin errores」：%s' % (sh and sh[0]['text']))
    b.close()
    b, pg, errs = page(p, settings=dict(base, lang='en'))
    tm, er = to_result(pg, 0)
    pg.click('#shareBtn'); pg.wait_for_timeout(200)
    sh = pg.evaluate("window.__shared")
    R.check(sh and 'in %s with no mistakes' % tm in sh[0]['text'], '英文 0 錯：「with no mistakes」：%s' % (sh and sh[0]['text']))
    b.close()

    print('分享選單的各種結果')
    b, pg, errs = page(p, settings=base, share='abort')
    to_result(pg); before = pg.inner_text('#shareBtn')
    pg.click('#shareBtn'); pg.wait_for_timeout(200)
    R.check(pg.inner_text('#shareBtn') == before and pg.evaluate("window.__copied") == [], '玩家關掉選單：文字不變、不複製')
    b.close()
    b, pg, errs = page(p, settings=base, share='none')
    to_result(pg); pg.click('#shareBtn'); pg.wait_for_timeout(250)
    cp = pg.evaluate("window.__copied")
    R.check(len(cp) == 1 and cp[0].endswith('\n' + URL), '不支援分享選單：複製「句子＋連結」')
    R.check('Copiado' in pg.inner_text('#shareBtn'), '按鈕顯示已複製')
    pg.wait_for_timeout(2500)
    R.check(pg.inner_text('#shareBtn') == 'Compartir resultado', '約 2 秒後文字恢復')
    b.close()
    b, pg, errs = page(p, settings=base, share='none', clip='fail')
    to_result(pg); pg.click('#shareBtn'); pg.wait_for_timeout(250)
    R.check('No se pudo' in pg.inner_text('#shareBtn'), '連複製也失敗：顯示複製失敗')
    b.close()
    b, pg, errs = page(p, settings=base, share='hang')
    to_result(pg)
    pg.evaluate("document.getElementById('shareBtn').click();document.getElementById('shareBtn').click()"); pg.wait_for_timeout(900)
    R.check(pg.evaluate("window.__shared.length") == 1, '連點兩下只分享一次')
    b.close()

    print('?ref=share 記號')
    def refcase(query, label, expect):
        b, pg, errs = page(p, settings=base, query=query, wait=3200)
        pg.click('#startBtn'); pg.wait_for_timeout(700)
        o = [x for x in ops(pg) if x['p'].startswith('visits/') or (x['k'] == 'add' and x['p'] == 'plays')]
        R.check(len(o) >= 2 and all((x['d'].get('ref') == expect) if expect else ('ref' not in x['d']) for x in o), '%s %s' % (label, o))
        if expect: R.check(pg.evaluate("sessionStorage.getItem('hg.ref')") == expect, '記號暫存在 sessionStorage')
        b.close()
    refcase('?ref=share', '訪客與開始紀錄都帶 ref=share', 'share')
    refcase('', '沒有 ref：紀錄不帶 ref 欄位', None)
    refcase('?ref=BAD%20x!', '不合法的 ref 被忽略', None)
    refcase('?ref=Share', '大寫 ref 轉成小寫', 'share')

print('FAILS', R.fails); sys.exit(1 if R.fails else 0)
