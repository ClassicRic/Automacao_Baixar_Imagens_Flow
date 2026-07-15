"""
╔══════════════════════════════════════════════════════════╗
║         FLOW IMAGE DOWNLOADER  —  Python + Playwright    ║
║         (modo lote — imagens de cima para baixo)         ║
╚══════════════════════════════════════════════════════════╝
PRÉ-REQUISITOS:
  pip install playwright
  playwright install chromium

COMO USAR:
  1. Rode 1_abrir_chrome.ps1
  2. Logue, abra o projeto Flow, deixe as imagens visíveis
  3. python baixar_flow.py
"""

import asyncio
import re
import time
import shutil
from pathlib import Path
from playwright.async_api import async_playwright

# ── CONFIGURAÇÕES ──────────────────────────────────────────────
PASTA_DESTINO      = Path.home() / "Downloads" / "projeto flow"
PASTA_DOWNLOADS    = Path.home() / "Downloads"   # pasta padrão do Chrome
DELAY_MENU         = 1.5   # segundos após botão direito (menu aparecer)
DELAY_HOVER_BAIXAR = 1.2   # segundos no hover de "Baixar" (submenu aparecer)
DELAY_ENTRE_DL     = 3.5   # segundos entre cada download
TIMEOUT_ARQUIVO    = 50    # segundos esperando o arquivo aparecer na pasta
TAMANHO_MINIMO_IMG = 80    # px — ignora ícones pequenos
CDP_URL            = "http://localhost:9222"
# ──────────────────────────────────────────────────────────────

EXTENSOES_IMAGEM = {".png", ".jpg", ".jpeg", ".webp"}
EXTENSOES_TEMP   = {".crdownload", ".part", ".tmp", ".download"}

# ── JS: encontra o container scrollável principal ──────────────
JS_CONTAINER = """
() => {
    const els = Array.from(document.querySelectorAll('*'));
    const sc = els.filter(el => {
        const s = window.getComputedStyle(el);
        return /auto|scroll/.test(s.overflow + s.overflowY)
            && el.scrollHeight > el.clientHeight + 100;
    });
    sc.sort((a, b) => b.scrollHeight - a.scrollHeight);
    const c = sc[0] || document.documentElement;
    return { scrollTop: c.scrollTop, scrollHeight: c.scrollHeight, clientHeight: c.clientHeight };
}
"""

# ── JS: seta scrollTop e retorna o valor real ──────────────────
JS_SET_SCROLL = """
(top) => {
    const els = Array.from(document.querySelectorAll('*'));
    const sc = els.filter(el => {
        const s = window.getComputedStyle(el);
        return /auto|scroll/.test(s.overflow + s.overflowY)
            && el.scrollHeight > el.clientHeight + 100;
    });
    sc.sort((a, b) => b.scrollHeight - a.scrollHeight);
    const c = sc[0] || document.documentElement;
    c.scrollTop = top;
    return c.scrollTop;
}
"""

# ── JS: retorna imgs visíveis >= minSize com posição absoluta ──
JS_GET_IMGS = """
(minSize) => {
    const els = Array.from(document.querySelectorAll('*'));
    const sc = els.filter(el => {
        const s = window.getComputedStyle(el);
        return /auto|scroll/.test(s.overflow + s.overflowY)
            && el.scrollHeight > el.clientHeight + 100;
    });
    sc.sort((a, b) => b.scrollHeight - a.scrollHeight);
    const container = sc[0] || document.documentElement;
    const scrollTop = container.scrollTop;

    return Array.from(document.querySelectorAll('img'))
        .map(img => {
            const r = img.getBoundingClientRect();
            return {
                absY: Math.round(scrollTop + r.top),
                absX: Math.round(r.left),
                vpY:  r.top, vpX: r.left,
                w: r.width,  h:   r.height
            };
        })
        .filter(i =>
            i.w >= minSize && i.h >= minSize &&
            i.vpY > -i.h  && i.vpY < window.innerHeight + i.h
        );
}
"""

JS_FIND_VISIBLE_TEXT_NEAR = """
({ text, originX, originY, maxDistance }) => {
    const wanted = text.toLowerCase();
    const candidates = Array.from(document.querySelectorAll(
        '[role="menuitem"], li, button, div, span'
    ));

    const visible = candidates
        .map(el => {
            const r = el.getBoundingClientRect();
            const style = window.getComputedStyle(el);
            const label = (el.innerText || el.textContent || '').trim();
            if (!label.toLowerCase().includes(wanted)) return null;
            if (r.width < 8 || r.height < 8) return null;
            if (r.width > 600 || r.height > 120) return null;
            if (style.visibility === 'hidden' || style.display === 'none') return null;
            if (r.bottom < 0 || r.right < 0 || r.top > innerHeight || r.left > innerWidth) return null;

            const cx = r.left + r.width / 2;
            const cy = r.top + r.height / 2;
            const distance = Math.hypot(cx - originX, cy - originY);
            if (distance > maxDistance) return null;

            return {
                x: cx,
                y: cy,
                left: r.left,
                top: r.top,
                width: r.width,
                height: r.height,
                distance,
                label
            };
        })
        .filter(Boolean);

    visible.sort((a, b) => a.distance - b.distance);
    return visible[0] || null;
}
"""

JS_FIND_SUBMENU_2K = """
({ baixarBox }) => {
    const candidates = Array.from(document.querySelectorAll(
        '[role="menuitem"], li, button, div, span'
    ));

    const visible = candidates
        .map(el => {
            const r = el.getBoundingClientRect();
            const style = window.getComputedStyle(el);
            const label = (el.innerText || el.textContent || '').trim();
            const normalized = label.toLowerCase();
            if (!normalized.includes('2k')) return null;
            if (!normalized.includes('aumentada') && !normalized.includes('upscaled')) return null;
            if (r.width < 8 || r.height < 8) return null;
            if (r.width > 600 || r.height > 120) return null;
            if (style.visibility === 'hidden' || style.display === 'none') return null;
            if (r.bottom < 0 || r.right < 0 || r.top > innerHeight || r.left > innerWidth) return null;

            const cx = r.left + r.width / 2;
            const cy = r.top + r.height / 2;
            const expectedX = baixarBox.left + baixarBox.width + r.width / 2;
            const expectedY = baixarBox.top + baixarBox.height / 2;
            const distance = Math.hypot(cx - expectedX, cy - expectedY);

            return {
                x: cx,
                y: cy,
                left: r.left,
                top: r.top,
                width: r.width,
                height: r.height,
                distance,
                label
            };
        })
        .filter(Boolean);

    visible.sort((a, b) => a.distance - b.distance);
    return visible[0] || null;
}
"""


# ─────────────────────────────────────────────────────────────
#  Utilitários de arquivo
# ─────────────────────────────────────────────────────────────

def criar_pasta(caminho: Path):
    caminho.mkdir(parents=True, exist_ok=True)
    print(f"📁 Pasta de destino: {caminho}")


def arquivos_imagem(pasta: Path) -> set[Path]:
    """Retorna arquivos de imagem completos (sem .crdownload etc.)"""
    return {
        f for f in pasta.iterdir()
        if f.is_file()
        and f.suffix.lower() in EXTENSOES_IMAGEM
        and f.suffix.lower() not in EXTENSOES_TEMP
    }


def proxima_cena(pasta: Path) -> tuple[int, str]:
    """
    Encontra o maior prefixo numerico em arquivos tipo 01_cena/01_cenas
    e retorna o proximo numero para continuar a sequencia.
    """
    maior = 0
    sufixo = "cena"
    for arquivo in arquivos_imagem(pasta):
        match = re.match(r"^(\d+)_(cenas?)$", arquivo.stem, re.IGNORECASE)
        if match:
            numero = int(match.group(1))
            if numero >= maior:
                maior = numero
                sufixo = match.group(2).lower()
    return maior + 1, sufixo


def aguardar_novo_arquivo(pastas: list[Path], antes: dict[Path, set], timeout: int) -> Path | None:
    """
    Monitora múltiplas pastas. Retorna o Path do primeiro arquivo novo
    que aparecer (completo), ou None se timeout.
    """
    inicio = time.time()
    while time.time() - inicio < timeout:
        for pasta in pastas:
            try:
                agora   = arquivos_imagem(pasta)
                novos   = agora - antes[pasta]
                if novos:
                    arq = sorted(novos, key=lambda f: f.stat().st_mtime)[-1]
                    time.sleep(0.8)   # aguarda finalizar escrita
                    return arq
            except Exception:
                pass
        time.sleep(0.4)
    return None


# ─────────────────────────────────────────────────────────────
#  Coleta de cards (posições absolutas — imune ao DOM virtual)
# ─────────────────────────────────────────────────────────────

async def coletar_posicoes(page) -> list[dict]:
    print("📜 Rolando a página e coletando posições dos cards...")

    vp_h   = (page.viewport_size or {}).get('height', 800)
    passo  = int(vp_h * 0.55)

    await page.evaluate(JS_SET_SCROLL, 0)
    await asyncio.sleep(1.0)

    info       = await page.evaluate(JS_CONTAINER)
    scroll_max = max(0, info['scrollHeight'] - info['clientHeight'])

    cards_por_pos: dict[tuple, dict] = {}
    scroll_atual  = 0
    passos_sem_novo = 0

    while True:
        imgs = await page.evaluate(JS_GET_IMGS, TAMANHO_MINIMO_IMG)
        novos = 0
        for img in imgs:
            chave = (round(img['absY'] / 25) * 25,
                     round(img['absX'] / 25) * 25)
            if chave not in cards_por_pos:
                cards_por_pos[chave] = img
                novos += 1

        if novos:
            passos_sem_novo = 0
            print(f"  → {len(cards_por_pos)} cards até agora (scroll {scroll_atual}px)...")
        else:
            passos_sem_novo += 1

        if scroll_atual >= scroll_max or passos_sem_novo >= 4:
            break

        scroll_atual = min(scroll_atual + passo, scroll_max)
        await page.evaluate(JS_SET_SCROLL, scroll_atual)
        await asyncio.sleep(0.9)

    # Volta ao topo
    await page.evaluate(JS_SET_SCROLL, 0)
    await asyncio.sleep(0.8)

    ordenados = sorted(cards_por_pos.values(), key=lambda c: (c['absY'], c['absX']))
    print(f"✅ Total: {len(ordenados)} cards coletados.")
    return ordenados


# ─────────────────────────────────────────────────────────────
#  Download de uma imagem
# ─────────────────────────────────────────────────────────────

async def baixar_por_coordenada(page, card: dict, numero: int,
                                 pasta_destino: Path,
                                 monitorar: list[Path],
                                 antes: dict[Path, set],
                                 sufixo_nome: str) -> bool:
    """
    1. Scroll para o card ficar visível
    2. Botão direito no CENTRO-ESQUERDO do card (na thumbnail, não no ícone ⬇️)
    3. Hover em 'Baixar' → submenu
    4. Clica em '2K'
    5. Monitora pastas pelo arquivo novo → renomeia e move
    """
    try:
        vp_h = (page.viewport_size or {}).get('height', 800)

        # ── Rola para o card ficar visível ──
        target_scroll = max(0, card['absY'] - int(vp_h * 0.30))
        real_scroll   = await page.evaluate(JS_SET_SCROLL, target_scroll)
        await asyncio.sleep(0.6)

        # ── Coordenadas de viewport ──
        # Clica no 1/3 esquerdo da largura do card (na thumbnail),
        # evitando o ícone ⬇️ que fica à direita.
        vp_y = card['absY'] - real_scroll + card['h'] * 0.5
        vp_x = card['absX'] + card['w'] * 0.20   # ← 20% da largura = lado esquerdo

        # Sanidade: card deve estar na viewport
        if vp_y < 10 or vp_y > vp_h - 10:
            target_scroll = max(0, card['absY'] - int(vp_h * 0.5))
            real_scroll   = await page.evaluate(JS_SET_SCROLL, target_scroll)
            await asyncio.sleep(0.5)
            vp_y = card['absY'] - real_scroll + card['h'] * 0.5

        # ── Snapshot antes do clique ──
        for pasta in monitorar:
            antes[pasta] = arquivos_imagem(pasta)

        # ── Botão direito no card ──
        await page.mouse.click(vp_x, vp_y, button="right")
        await asyncio.sleep(DELAY_MENU)

        # ── Hover em 'Baixar' ──
        baixar_item = await page.evaluate(
            JS_FIND_VISIBLE_TEXT_NEAR,
            {
                "text": "Baixar",
                "originX": vp_x,
                "originY": vp_y,
                "maxDistance": 520,
            },
        )
        if not baixar_item:
            baixar_item = await page.evaluate(
                JS_FIND_VISIBLE_TEXT_NEAR,
                {
                    "text": "Download",
                    "originX": vp_x,
                    "originY": vp_y,
                    "maxDistance": 520,
                },
            )

        if not baixar_item:
            print(f"  ⚠️  'Baixar' não encontrado no menu (img {numero})")
            await page.keyboard.press("Escape")
            return False

        await page.mouse.move(baixar_item["x"], baixar_item["y"])
        await asyncio.sleep(DELAY_HOVER_BAIXAR)

        # ── Clica em '2K' ──
        opcao_2k = await page.evaluate(JS_FIND_SUBMENU_2K, {"baixarBox": baixar_item})

        if not opcao_2k:
            print(f"  ⚠️  Opção '2K' não encontrada (img {numero})")
            await page.keyboard.press("Escape")
            return False

        await page.mouse.click(opcao_2k["x"], opcao_2k["y"])
        print(f"  ⏳ Aguardando arquivo... (máx {TIMEOUT_ARQUIVO}s)")

        # ── Monitora pastas pelo arquivo novo ──
        novo_arq = await asyncio.get_event_loop().run_in_executor(
            None,
            aguardar_novo_arquivo,
            monitorar,
            antes,
            TIMEOUT_ARQUIVO
        )

        if novo_arq is None:
            print(f"  ⚠️  Arquivo não apareceu em {TIMEOUT_ARQUIVO}s (img {numero})")
            return False

        # ── Move/renomeia para pasta_destino ──
        ext     = novo_arq.suffix or ".png"
        nome    = f"{numero:02d}_{sufixo_nome}{ext}"
        destino = pasta_destino / nome

        if novo_arq.parent != pasta_destino:
            shutil.move(str(novo_arq), str(destino))
        else:
            novo_arq.rename(destino)

        print(f"  ✅ Salvo: {nome}")
        return True

    except Exception as e:
        print(f"  ❌ Erro na imagem {numero}: {e}")
        try:
            await page.keyboard.press("Escape")
        except Exception:
            pass
        return False


# ─────────────────────────────────────────────────────────────
#  Main
# ─────────────────────────────────────────────────────────────

async def main():
    print()
    print("══════════════════════════════════════════════")
    print("   FLOW IMAGE DOWNLOADER  —  Modo Lote        ")
    print("   Ordem: de cima para baixo = 01, 02, 03...  ")
    print("══════════════════════════════════════════════")
    print()

    criar_pasta(PASTA_DESTINO)
    print()

    # Pastas a monitorar (destino + downloads padrão do Chrome)
    pastas_monitorar = [PASTA_DESTINO]
    if PASTA_DOWNLOADS != PASTA_DESTINO:
        pastas_monitorar.append(PASTA_DOWNLOADS)

    async with async_playwright() as pw:

        try:
            browser = await pw.chromium.connect_over_cdp(CDP_URL)
        except Exception as e:
            print(f"❌ Não conectou ao Chrome na porta 9222.")
            print(f"   Execute 1_abrir_chrome.ps1 primeiro! Detalhe: {e}")
            return

        if not browser.contexts or not browser.contexts[0].pages:
            print("❌ Nenhuma aba encontrada.")
            return

        context = browser.contexts[0]
        page    = next(
            (p for p in context.pages if "labs.google" in p.url or "flow" in p.url.lower()),
            context.pages[0]
        )

        # ── Configura download via CDP → PASTA_DESTINO ──
        try:
            cdp = await context.new_cdp_session(page)
            await cdp.send("Browser.setDownloadBehavior", {
                "behavior": "allow",
                "downloadPath": str(PASTA_DESTINO),
                "eventsEnabled": True,
            })
            print(f"⚙️  Downloads → {PASTA_DESTINO}")
        except Exception as e:
            print(f"⚠️  CDP config falhou ({e}) — monitorando pasta Downloads padrão")

        print(f"🌐 Aba: {page.url}\n")

        try:
            await page.wait_for_load_state("networkidle", timeout=10_000)
        except Exception:
            pass
        await asyncio.sleep(1.5)

        # ── Fase 1: coleta posições ──
        cards = await coletar_posicoes(page)

        if not cards:
            print("❌ Nenhuma imagem encontrada.")
            try:
                await page.screenshot(path=str(PASTA_DESTINO / "DEBUG.png"))
                print(f"   Screenshot: {PASTA_DESTINO / 'DEBUG.png'}")
            except Exception:
                pass
            await browser.disconnect()
            return

        print(f"\n📸 {len(cards)} imagens para baixar.\n")

        # ── Fase 2: download em ordem ──
        numero_inicial, sufixo_nome = proxima_cena(PASTA_DESTINO)
        print(f"Comecando em {numero_inicial:02d}_{sufixo_nome}")

        antes: dict[Path, set] = {p: arquivos_imagem(p) for p in pastas_monitorar}
        sucesso = erros = 0

        for i, card in enumerate(cards):
            numero = numero_inicial + i
            print(f"Baixando {i + 1:02d}/{len(cards):02d} como {numero:02d}_{sufixo_nome}...")
            ok = await baixar_por_coordenada(
                page, card, numero, PASTA_DESTINO, pastas_monitorar, antes, sufixo_nome
            )
            if ok:
                sucesso += 1
            else:
                erros += 1
            if i < len(cards) - 1:
                await asyncio.sleep(DELAY_ENTRE_DL)

        print()
        print("══════════════════════════════════════════════")
        print(f"✅ Finalizado!  Sucesso: {sucesso}  Erros: {erros}")
        print(f"   Pasta: {PASTA_DESTINO}")
        print("══════════════════════════════════════════════")

        await browser.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
