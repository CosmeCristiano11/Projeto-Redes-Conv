-- =============================================================
--  Segurança Residencial Inteligente – Esquema do banco de dados
--  Cenário: Cosme (Servidor, câmeras e decisão)
-- =============================================================

CREATE DATABASE IF NOT EXISTS seguranca CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE seguranca;

-- -----------------------------------------------------------
-- Tabela principal: cada evento detectado pelo sistema
-- -----------------------------------------------------------
CREATE TABLE IF NOT EXISTS ocorrencias (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    timestamp     DATETIME      NOT NULL DEFAULT NOW(),
    camera        VARCHAR(50)   NOT NULL,          -- ex: "portao", "fundos", "lateral_esq"
    objeto        VARCHAR(50)   NOT NULL,          -- "pessoa", "gato", "desconhecido"
    score         FLOAT         NOT NULL,          -- confiança do modelo: 0.0 a 1.0
    nivel         TINYINT       NOT NULL DEFAULT 0,-- 0=ignorado, 1=registrado, 2=alarme, 3=escalado
    clip_path     VARCHAR(255)  DEFAULT NULL,      -- caminho do vídeo gravado (se houver)
    observacao    TEXT          DEFAULT NULL
) ENGINE=InnoDB;

-- -----------------------------------------------------------
-- Tabela de ações: o que o sistema fez em resposta a cada ocorrência
-- -----------------------------------------------------------
CREATE TABLE IF NOT EXISTS acoes (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    ocorrencia_id   INT          NOT NULL,
    timestamp       DATETIME     NOT NULL DEFAULT NOW(),
    acao            VARCHAR(100) NOT NULL,         -- "luz_acionada", "sirene_ligada", "notificacao_enviada", "ligacao_sip"
    detalhe         TEXT         DEFAULT NULL,     -- informação extra (ex: número discado, mensagem enviada)
    CONSTRAINT fk_ocorrencia FOREIGN KEY (ocorrencia_id) REFERENCES ocorrencias(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- -----------------------------------------------------------
-- Dados de exemplo para testes (pode remover em produção)
-- -----------------------------------------------------------
INSERT INTO ocorrencias (timestamp, camera, objeto, score, nivel, observacao) VALUES
    (NOW() - INTERVAL 5 MINUTE, 'portao',      'gato',   0.78, 0, 'Falso alarme – gato no muro'),
    (NOW() - INTERVAL 3 MINUTE, 'fundos',      'pessoa', 0.91, 2, 'Pessoa detectada nos fundos'),
    (NOW() - INTERVAL 1 MINUTE, 'lateral_esq', 'pessoa', 0.85, 2, 'Pessoa detectada na lateral');

INSERT INTO acoes (ocorrencia_id, timestamp, acao, detalhe) VALUES
    (2, NOW() - INTERVAL 3 MINUTE, 'luz_acionada',         'Refletor zona fundos'),
    (2, NOW() - INTERVAL 3 MINUTE, 'sirene_ligada',        NULL),
    (2, NOW() - INTERVAL 3 MINUTE, 'notificacao_enviada',  'Proprietário notificado via SIP'),
    (3, NOW() - INTERVAL 1 MINUTE, 'luz_acionada',         'Refletor zona lateral'),
    (3, NOW() - INTERVAL 1 MINUTE, 'sirene_ligada',        NULL);
