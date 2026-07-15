# 📥 Flow Image Downloader — Python

Baixa todas as imagens de um projeto Google Flow AI em ordem, 2K aumentada, nomeadas 01, 02, 03...

---

## 📁 Arquivos

| Arquivo | Função |
|---|---|
| `1_abrir_chrome.ps1` | Abre o Chrome com debugging ativo |
| `baixar_flow.py` | Script principal de download |
| `debug_inspecionar.py` | Use se o script principal não encontrar imagens |

---

## 🚀 Passo a passo

### 1. Instalar dependências (só uma vez)
```
pip install playwright
playwright install chromium
```

### 2. Abrir o Chrome especial
Clique com botão direito em `1_abrir_chrome.ps1` → **Executar com PowerShell**

### 3. Preparar o Flow
No Chrome que abriu:
- Faça login no Google
- Acesse `labs.google/fx`
- Abra o projeto com as imagens
- Deixe a página com os cards visíveis
ATENÇÃO: No google flow deixe as imagens organizadas por lote e ordenado por "mais antigos", e deixe o scroll no topo da pagina.

### 4. Rodar o script
```
python baixar_flow.py
```

As imagens serão salvas em: `C:\Users\VOCE\Downloads\projeto flow\`

---

## ❓ Se não encontrar imagens

Rode o script de debug:
```
python debug_inspecionar.py
```
Ele mostra quais seletores funcionam e salva um screenshot.  
Copie o resultado e ajuste o seletor no `baixar_flow.py`.

---

## ⚙️ Configurações no topo do `baixar_flow.py`

```python
PASTA_DESTINO = ...        # Onde salvar (padrão: Downloads/projeto flow)
DELAY_ENTRE_IMAGENS = 3.5  # Pausa entre cada download
DELAY_MENU = 1.2           # Tempo para o menu abrir
DELAY_SUBMENU = 0.8        # Tempo para o submenu aparecer
```
