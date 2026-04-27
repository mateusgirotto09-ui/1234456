import sqlite3

def init_db():
    conn = sqlite3.connect('lancheria.db')
    c = conn.cursor()
    
    c.execute('''CREATE TABLE IF NOT EXISTS produtos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nome TEXT NOT NULL,
        descricao TEXT,
        preco REAL NOT NULL,
        categoria TEXT,
        disponivel BOOLEAN DEFAULT 1,
        estoque_atual INTEGER DEFAULT 50,
        estoque_minimo INTEGER DEFAULT 5,
        custo REAL DEFAULT 0
    )''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS pedidos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        cliente_nome TEXT,
        cliente_telefone TEXT,
        data_hora TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        status TEXT DEFAULT 'pendente',
        total REAL,
        forma_pagamento TEXT,
        observacao TEXT
    )''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS itens_pedido (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        pedido_id INTEGER,
        produto_id INTEGER,
        quantidade INTEGER,
        preco_unitario REAL
    )''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS estoque_entradas (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        produto_id INTEGER,
        quantidade INTEGER,
        data_hora TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        observacao TEXT
    )''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS caixa (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        tipo TEXT,
        valor REAL,
        descricao TEXT,
        data_hora TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS config (
        id INTEGER PRIMARY KEY CHECK(id = 1),
        nome_loja TEXT DEFAULT 'Lancheria do Mateus',
        telefone_whatsapp TEXT DEFAULT '5551991730171',
        mensagem_padrao TEXT DEFAULT 'Ola',
        chave_pix TEXT DEFAULT '',
        taxa_entrega REAL DEFAULT 0
    )''')
    
    c.execute("INSERT OR IGNORE INTO config (id) VALUES (1)")
    
    c.execute('SELECT COUNT(*) FROM produtos')
    count = c.fetchone()[0]
    
    if count == 0:
        produtos = [
            ('Xis Salada', 'Pao, queijo, alface', 25.00, 'Xis', 50, 5, 0),
            ('Xis Bacon', 'Pao, bacon, queijo', 30.00, 'Xis', 50, 5, 0),
            ('Coca-Cola 2L', 'Refrigerante', 12.00, 'Bebidas', 50, 10, 0),
            ('Frango Assado', 'Frango inteiro', 45.00, 'Frango Assado', 50, 3, 0),
        ]
        c.executemany('INSERT INTO produtos (nome, descricao, preco, categoria, estoque_atual, estoque_minimo, custo) VALUES (?,?,?,?,?,?,?)', produtos)
        print("✅ 4 produtos criados com estoque 50!")
    else:
        print(f"✅ Banco com {count} produtos")
    
    conn.commit()
    conn.close()

def get_db():
    return sqlite3.connect('lancheria.db')