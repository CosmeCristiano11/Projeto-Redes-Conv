# Cenário 2 – Cosme: Servidor, câmeras e decisão

> **Disciplina:** Redes Convergentes – IFPB  
> **Projeto:** Segurança Residencial Inteligente  
> **Responsável:** Cosme

---

## O que este repositório faz

Recebe eventos de detecção de objetos (câmeras via Frigate ou simulador de testes) por MQTT,
aplica a **regra de votos** do projeto e registra cada ocorrência e ação tomada em um banco **MySQL**.

```
Câmera / Frigate
      │
      ▼ MQTT (tópico: casa/frigate/events)
 src/mqtt_listener.py   ←── regra de votos (níveis 0–3)
      │
      ▼
   MySQL (banco: seguranca)
   ├── ocorrencias   (o que foi detectado)
   └── acoes         (o que o sistema fez)
```

---

## Estrutura do projeto

```
cenario-cosme/
├── README.md                  # este arquivo
├── requirements.txt           # dependências Python
├── src/
│   ├── mqtt_listener.py       # script principal
│   └── simular_evento.py      # simulador de testes locais
└── banco/
    └── schema.sql             # criação das tabelas + dados de exemplo
```

---

## Pré-requisitos

| Ferramenta | Versão mínima | Para que serve |
|---|---|---|
| Python | 3.8+ | Executar o listener e o simulador |
| MySQL Server | 8.0+ | Banco de dados |
| Mosquitto (broker MQTT) | qualquer | Receber/publicar mensagens MQTT |

---

## 1. Instalação do ambiente

### 1.1 MySQL

```bash
# Debian / Ubuntu / Mint
sudo apt update
sudo apt install mysql-server -y
sudo systemctl start mysql
sudo systemctl enable mysql

# Fedora / RHEL
sudo dnf install mysql-server -y
sudo systemctl start mysqld
sudo systemctl enable mysqld
```

Acesse o MySQL e crie o usuário do projeto:

```bash
sudo mysql
```

```sql
CREATE USER 'cosme'@'localhost' IDENTIFIED BY 'senha123';
GRANT ALL PRIVILEGES ON seguranca.* TO 'cosme'@'localhost';
FLUSH PRIVILEGES;
EXIT;
```

### 1.2 Mosquitto (broker MQTT)

```bash
# Debian / Ubuntu / Mint
sudo apt install mosquitto mosquitto-clients -y
sudo systemctl start mosquitto
sudo systemctl enable mosquitto

# Fedora / RHEL
sudo dnf install mosquitto -y
sudo systemctl start mosquitto
sudo systemctl enable mosquitto
```

Verifique se está rodando:

```bash
sudo systemctl status mosquitto
```

### 1.3 Python e dependências

Na raiz do projeto:

```bash
pip3 install -r requirements.txt
```

> **Nota:** se receber erro de permissão, use `pip3 install --user -r requirements.txt`

> **Nota:** caso ocorra o erro `externally-managed-environment` ao instalar as dependências, crie e ative um ambiente virtual com `python3 -m venv .venv && source .venv/bin/activate` antes de executar `pip install -r requirements.txt` (sempre que abrir um novo terminal, ative o ambiente novamente com `source .venv/bin/activate` para dar continuidade).

---

## 2. Criando o banco de dados

Com o MySQL rodando, execute o schema:

```bash
mysql -u cosme -psenha123 < banco/schema.sql
```

Verifique se foi criado corretamente:

```bash
mysql -u cosme -psenha123 -e "USE seguranca; SHOW TABLES; SELECT * FROM ocorrencias;"
```

Você deve ver as tabelas `ocorrencias` e `acoes`, e três linhas de exemplo já inseridas.

---

## 3. Executando o listener

```bash
python3 src/mqtt_listener.py
```

Saída esperada:

```
2024-01-01 10:00:00 [INFO] Conectando ao MySQL em localhost:3306/seguranca ...
2024-01-01 10:00:00 [INFO] MySQL conectado com sucesso.
2024-01-01 10:00:00 [INFO] Conectado ao broker MQTT (localhost:1883)
2024-01-01 10:00:00 [INFO] Assinando tópico: casa/frigate/events
```

O listener fica aguardando mensagens. **Deixe este terminal aberto.**

---

## 4. Testando com o simulador

Abra um **segundo terminal** e use o simulador para publicar eventos:

```bash
# Gato no portão (score 0.75) → ignorado, nível 0
python3 src/simular_evento.py gato portao 0.75

# Pessoa nos fundos (score 0.91) → nível 2 (sirene + notificação)
python3 src/simular_evento.py pessoa fundos 0.91

# Pessoa na lateral → segunda zona ativa, confirma nível 2
python3 src/simular_evento.py pessoa lateral_esq 0.88

# Sem argumentos → evento padrão (pessoa, fundos, 0.91)
python3 src/simular_evento.py
```

No terminal do listener você verá os logs de cada evento processado.

---

## 5. Verificando o banco após os testes

```bash
mysql -u cosme -psenha123 seguranca
```

```sql
-- Ver todas as ocorrências
SELECT id, timestamp, camera, objeto, score, nivel FROM ocorrencias ORDER BY id DESC;

-- Ver as ações de cada ocorrência
SELECT o.id, o.objeto, o.nivel, a.acao, a.detalhe
FROM ocorrencias o
JOIN acoes a ON a.ocorrencia_id = o.id
ORDER BY o.id DESC, a.id;
```

---

## 6. Variáveis de ambiente (opcional)

Você pode sobrescrever qualquer configuração sem editar o código:

```bash
export DB_USER=cosme
export DB_PASSWORD=senha123
export DB_NAME=seguranca
export MQTT_HOST=localhost
export MQTT_PORT=1883
export MQTT_TOPIC=casa/frigate/events

python3 src/mqtt_listener.py
```

---

## 7. Regra de votos (resumo)

| Objeto detectado | Score | Resultado |
|---|---|---|
| gato, cachorro, folha... | qualquer | Nível 0 – apenas registra no banco, nenhuma ação |
| pessoa | < 0.80 | Nível 1 – registra + acende luz da zona |
| pessoa | ≥ 0.80 (1 zona) | Nível 1 – registra + acende luz |
| pessoa | ≥ 0.80 (2 zonas em < 30 s) | Nível 2 – sirene + TTS + notificação |
| pessoa | persistindo > 60 s | Nível 3 – escala para contato secundário |

---

## 8. Problemas comuns

**"Can't connect to MySQL server"**
```bash
sudo systemctl start mysql   # ou mysqld, dependendo da distro
```

**"Connection refused" no MQTT**
```bash
sudo systemctl start mosquitto
```

**"ModuleNotFoundError: No module named 'paho'"**
```bash
pip3 install -r requirements.txt
```

**"Access denied for user 'cosme'"**
```bash
sudo mysql -e "CREATE USER 'cosme'@'localhost' IDENTIFIED BY 'senha123'; GRANT ALL ON seguranca.* TO 'cosme'@'localhost'; FLUSH PRIVILEGES;"
```

---

## 9. Subindo para o GitHub

```bash
git init
git add .
git commit -m "feat: listener MQTT + schema MySQL (cenário Cosme)"
git branch -M main
git remote add origin https://github.com/SEU_USUARIO/SEU_REPOSITORIO.git
git push -u origin main
```

> Substitua `SEU_USUARIO` e `SEU_REPOSITORIO` pelo seu usuário e nome do repositório no GitHub.
