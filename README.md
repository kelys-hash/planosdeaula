# 📚 Meus Planos de Aula — BNCC

Sistema para organizar planos de aula da **Educação Infantil ao 5º ano** (Português, Matemática,
Ciências, História, Geografia e demais componentes). Cada plano fica ligado às habilidades da
**BNCC**, do **Referencial Curricular Gaúcho (RS)** e do **Documento Orientador de Caxias do Sul**.

Todo plano tem:

- 📖 **Momento da leitura** diário (livro, estratégia, minutos e perguntas)
- 🎲 **Dinâmica** para deixar a aula divertida (banco de ideias por componente)
- ✍️ **Atividade do quadro**, que os alunos copiam no caderno (tela em letras grandes para projetar)
- 🖨️ **Atividade para impressão**, uma folha A4 pronta, com cabeçalho e caça-palavras gerado sozinho
- Objetivos, desenvolvimento passo a passo, recursos, avaliação e observações

## Como usar

1. Instale o Python 3.10 ou mais novo (https://www.python.org — no Windows, marque *"Add Python to PATH"*).
2. Abra o terminal nesta pasta e instale as dependências:

```bash
pip install -r requirements.txt
```

3. Ligue o sistema:

```bash
python -m uvicorn app.main:app
```

4. Abra no navegador: **http://localhost:8000**

Na primeira vez, as **2.640 habilidades** (BNCC + RS + Caxias, da EI ao 5º ano) são carregadas sozinhas.
Os seus planos ficam guardados no arquivo `dados/planos.db`. **Faça cópia desse arquivo de vez em quando** (é o seu backup).

### As telas

| Tela | Para que serve |
|---|---|
| **Semana** | Vê os planos de segunda a sexta; avisa quando um dia está sem momento de leitura; abre o quadro e a folha; copia um plano para outro dia |
| **Novo plano** | Escolhe ano, componente e habilidades → **✨ Gerar sugestão de aula** → ajusta o que quiser → salva |
| **Habilidades trabalhadas** | Mostra quantas habilidades do ano já foram trabalhadas e quais **ainda faltam** |
| **BNCC** | Mostra o que está cadastrado e permite **colar mais habilidades** (do PPP da escola, por exemplo) |

## 🤖 Gerar aulas com o Claude

O botão **"Gerar aula com o Claude"** cria a aula completa a partir das habilidades escolhidas:
leitura (livro conhecido ou um texto curto original), dinâmica, cópia do quadro adequada à idade,
folha com **questões de verdade**, **gabarito** e sugestões de **adaptação/inclusão**.
No campo "Orientações para o Claude" você pode contar como é a turma ("agitada", "2 alunos não alfabetizados",
"quero usar a horta"). Depois é só revisar, ajustar e salvar.

**Configuração (uma vez só):**

1. Crie uma conta em **https://console.anthropic.com**, coloque créditos (Billing) e crie uma chave em **API Keys**.
   A assinatura do claude.ai (Pro/Max) **não** inclui a API: os créditos são comprados à parte.
2. Cole a chave (começa com `sk-ant-`) dentro do arquivo **`dados/chave_claude.txt`** (crie o arquivo se não existir).
3. Ligue o sistema de novo. O botão do Claude fica ativo.

⚠️ A chave é como uma senha: não envie esse arquivo para ninguém.

**Custo aproximado:** cada aula gerada custa por volta de US$ 0,10 a 0,20 (menos de R$ 1), com o modelo Claude Opus 5.5.
Para gastar menos, ligue o sistema com `PLANOS_ESFORCO_IA=low`. Também dá para usar outro modelo com
`PLANOS_MODELO_IA=claude-sonnet-5-5`.

Se o Claude recusar um pedido por engano, o sistema pede automaticamente a outro modelo.
A folha com gabarito fica em `/api/planos/{id}/impressao?gabarito=true` (link "gabarito" na tela da Semana).

## 📱 Colocar online (usar no celular)

O sistema já vem pronto para a internet: **login com senha**, tela adaptada ao celular,
**ícone na tela inicial** como um aplicativo e **backup** com um toque.

### Passo a passo no Render (render.com)

1. **GitHub:** crie uma conta em https://github.com, depois um repositório **privado** chamado `planos-de-aula`.
   Na página do repositório, clique em *Add file → Upload files* e arraste **todo o conteúdo da pasta**
   (menos `dados/chave_claude.txt`, se existir). Clique em *Commit changes*.
2. **Render:** crie uma conta em https://render.com (pode entrar com o GitHub).
   Clique em **New → Blueprint**, escolha o repositório `planos-de-aula` e confirme.
   O Render lê o arquivo `render.yaml` e configura tudo.
3. Ele vai pedir dois valores:
   - `PLANOS_SENHA`: a senha que você vai usar para entrar. Use uma senha forte, com 10 ou mais caracteres.
   - `ANTHROPIC_API_KEY`: a sua chave da API do Claude.
4. Espere a publicação terminar (alguns minutos). O endereço aparece no topo, algo como
   `https://planos-de-aula-xxxx.onrender.com`.
5. **No celular:** abra o endereço, entre com a senha e:
   - **iPhone (Safari):** botão Compartilhar → *Adicionar à Tela de Início*.
   - **Android (Chrome):** menu ⋮ → *Adicionar à tela inicial* ou *Instalar app*.

**Custos:** o Render cobra pelo serviço e pelo disco onde ficam os seus planos. O plano gratuito
**não serve**, porque apaga os dados a cada reinício. Confira os valores atuais em https://render.com/pricing.
O uso do Claude é cobrado à parte, na sua conta da Anthropic.

**Se o Blueprint não funcionar**, crie à mão: *New → Web Service*, escolha o repositório e preencha:
- Build Command: `pip install -r requirements.txt`
- Start Command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT --proxy-headers --forwarded-allow-ips="*"`
- Em *Disks*, adicione um disco montado em `/var/data`.
- Em *Environment*, crie as variáveis `PLANOS_DB=/var/data/planos.db`, `PLANOS_SENHA` e `ANTHROPIC_API_KEY`.

**Outras hospedagens** (Railway, Fly.io etc.): use o `Dockerfile` e monte um volume persistente em `/var/data`.

### Segurança e backup

- Sem `PLANOS_SENHA`, o sistema fica **aberto**. Online, sempre defina a senha.
- Depois de 5 senhas erradas, o acesso fica bloqueado por 15 minutos. Trocar a senha no Render desconecta todos os aparelhos.
- O botão **💾 Backup** baixa uma cópia completa (planos e habilidades). Faça isso toda semana e guarde no computador ou no Google Drive.
- A chave do Claude fica só nas variáveis do Render. Nunca coloque a chave no GitHub.

## A API (para integrar com outros programas)

Documentação interativa: **http://localhost:8000/docs**

| Método | Endereço | O que faz |
|---|---|---|
| GET | `/api/habilidades?ano=3&componente=LP&q=leitura&origem=Caxias` | Busca habilidades |
| GET | `/api/habilidades/{codigo}` | Detalhe da habilidade, mais as versões RS/Caxias ligadas a ela e os planos que a usaram |
| POST | `/api/bncc/importar-texto` | Importa texto colado: `(EF01LP01) Reconhecer...` |
| POST | `/api/bncc/importar-arquivo` | Importa arquivo `.csv`, `.json` ou `.txt` |
| POST | `/api/planos/esboco` | Sugestão rápida a partir de modelos, sem IA (`"salvar": true` já grava) |
| POST | `/api/planos/esboco-ia` | **Aula completa criada pelo Claude** (mesmos campos, mais `orientacoes`) |
| GET | `/api/ia/status` | Diz se a chave do Claude está configurada |
| POST/GET | `/api/ia/tarefas` · `/api/ia/tarefas/{id}` | Gera a aula com o Claude em segundo plano (a tela usa este) |
| GET | `/api/backup` | Baixa o banco de dados completo |
| GET/POST | `/api/planos` | Lista (filtros: `de`, `ate`, `turma`, `componente`, `habilidade`) e cria planos |
| GET/PUT/DELETE | `/api/planos/{id}` | Abre, altera e exclui um plano |
| POST | `/api/planos/{id}/duplicar` | Copia o plano para outra data/turma |
| GET | `/api/planos/{id}/impressao?escola=...&gabarito=true` | Folha A4 para imprimir (com gabarito opcional) |
| GET | `/api/planos/{id}/quadro` | Atividade do quadro em letras grandes |
| GET | `/api/semana?dia=2026-12-01` | Planos da semana |
| GET | `/api/relatorios/cobertura?ano=3&componente=MA` | Habilidades trabalhadas e as que faltam |
| GET | `/api/leitura-diaria?de=...&ate=...` | O que foi lido em cada dia |
| GET | `/api/sugestoes/dinamicas?componente=MA` | Banco de dinâmicas |

### Códigos entendidos

- `EF01LP01` (BNCC, 1º ano) · `EF35LP01` (bloco do 3º ao 5º ano) · `EI03EO01` (Educação Infantil, crianças pequenas)
- `EF01CI01RS-1` (Referencial Gaúcho) · `EF01CI02CX01` e `EF01CI06RS-1CX04` (Caxias do Sul)

## Personalizar

- **Dinâmicas e estratégias de leitura:** edite as listas em `app/sugestoes.py` e acrescente as suas.
- **Novos documentos em PDF:** `python -m ferramentas.extrair_pdf saida.json documento.pdf` (precisa de `pip install pypdf`);
  depois importe o JSON na API.
- `dados/revisar.txt` lista 59 habilidades que o PDF pode ter cortado na quebra de página. Vale conferir no documento original.

## Testes

```bash
pip install pytest httpx
python -m pytest
```
