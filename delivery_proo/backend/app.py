from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from database import init_db, get_db
import os

app = Flask(__name__, static_folder='../frontend/publico', static_url_path='/static')
CORS(app)
init_db()

# ============ API PÚBLICA (CARDÁPIO) ============
@app.route('/api/cardapio')
def cardapio_publico():
    conn = get_db()
    c = conn.cursor()
    c.execute('''SELECT id, nome, descricao, preco, categoria, estoque_atual 
                 FROM produtos WHERE disponivel = 1 AND estoque_atual > 0 
                 ORDER BY categoria, nome''')
    produtos = []
    for row in c.fetchall():
        produtos.append({'id': row[0], 'nome': row[1], 'descricao': row[2], 'preco': row[3], 'categoria': row[4], 'estoque': row[5]})
    conn.close()
    return jsonify(produtos)

@app.route('/api/config')
def config_loja():
    conn = get_db()
    c = conn.cursor()
    c.execute('SELECT * FROM config WHERE id = 1')
    row = c.fetchone()
    config = {'id': row[0], 'nome_loja': row[1], 'telefone_whatsapp': row[2], 'mensagem_padrao': row[3], 'chave_pix': row[4], 'taxa_entrega': row[5]}
    conn.close()
    return jsonify(config)

# ============ API DE PEDIDOS ============
@app.route('/api/pedido', methods=['POST'])
def criar_pedido():
    dados = request.json
    conn = get_db()
    c = conn.cursor()
    total = dados.get('total', sum(item['preco'] * item['quantidade'] for item in dados['itens']))
    c.execute('''INSERT INTO pedidos (cliente_nome, cliente_telefone, total, forma_pagamento, observacao) 
                 VALUES (?,?,?,?,?)''',
              (dados.get('cliente', 'Balcão'), dados.get('telefone', ''), total, dados.get('pagamento', 'Dinheiro'), dados.get('observacao', '')))
    pedido_id = c.lastrowid
    for item in dados['itens']:
        c.execute('''INSERT INTO itens_pedido (pedido_id, produto_id, quantidade, preco_unitario) VALUES (?,?,?,?)''',
                  (pedido_id, item['id'], item['quantidade'], item['preco']))
        c.execute('UPDATE produtos SET estoque_atual = estoque_atual - ? WHERE id = ?', (item['quantidade'], item['id']))
    c.execute('INSERT INTO caixa (tipo, valor, descricao) VALUES (?,?,?)', ('entrada', total, f'Pedido #{pedido_id}'))
    conn.commit()
    conn.close()
    return jsonify({'status': 'ok', 'pedido_id': pedido_id, 'total': total})

# ============ API LOGIN ============
@app.route('/api/login', methods=['POST'])
def api_login():
    dados = request.json
    if dados.get('senha', '') == 'mateus123':
        return jsonify({'status': 'ok', 'token': 'admin_autenticado'})
    return jsonify({'status': 'erro', 'mensagem': 'Senha incorreta'}), 401

# ============ API ADMIN ============
@app.route('/api/admin/produtos', methods=['GET', 'POST'])
def admin_produtos():
    if request.method == 'GET':
        conn = get_db()
        c = conn.cursor()
        c.execute('SELECT * FROM produtos ORDER BY categoria, nome')
        produtos = []
        for row in c.fetchall():
            produtos.append({'id': row[0], 'nome': row[1], 'descricao': row[2], 'preco': row[3], 'categoria': row[4], 'disponivel': row[5], 'estoque_atual': row[6], 'estoque_minimo': row[7], 'custo': row[8]})
        conn.close()
        return jsonify(produtos)
    dados = request.json
    conn = get_db()
    c = conn.cursor()
    c.execute('''INSERT INTO produtos (nome, descricao, preco, categoria, estoque_atual, estoque_minimo) VALUES (?,?,?,?,?,?)''',
              (dados['nome'], dados.get('descricao', ''), dados['preco'], dados.get('categoria', ''), dados.get('estoque', 0), dados.get('estoque_minimo', 5)))
    conn.commit()
    conn.close()
    return jsonify({'status': 'ok'}), 201

@app.route('/api/admin/produtos/<int:id>', methods=['PUT', 'DELETE'])
def editar_excluir_produto(id):
    conn = get_db()
    c = conn.cursor()
    if request.method == 'PUT':
        dados = request.json
        c.execute('''UPDATE produtos SET nome=?, descricao=?, preco=?, categoria=?, estoque_atual=?, estoque_minimo=?, disponivel=? WHERE id=?''',
                  (dados['nome'], dados.get('descricao', ''), dados['preco'], dados.get('categoria', ''), dados.get('estoque', 0), dados.get('estoque_minimo', 5), dados.get('disponivel', 1), id))
        conn.commit()
        conn.close()
        return jsonify({'status': 'atualizado'})
    c.execute('DELETE FROM produtos WHERE id=?', (id,))
    conn.commit()
    conn.close()
    return jsonify({'status': 'excluido'})

@app.route('/api/admin/estoque/entrada', methods=['POST'])
def entrada_estoque():
    dados = request.json
    conn = get_db()
    c = conn.cursor()
    c.execute('UPDATE produtos SET estoque_atual = estoque_atual + ? WHERE id = ?', (dados['quantidade'], dados['produto_id']))
    c.execute('INSERT INTO estoque_entradas (produto_id, quantidade, observacao) VALUES (?,?,?)', (dados['produto_id'], dados['quantidade'], dados.get('observacao', '')))
    conn.commit()
    conn.close()
    return jsonify({'status': 'ok'})

@app.route('/api/admin/pedidos')
def listar_pedidos():
    conn = get_db()
    c = conn.cursor()
    c.execute('SELECT * FROM pedidos ORDER BY data_hora DESC LIMIT 50')
    pedidos = []
    for row in c.fetchall():
        pedidos.append({'id': row[0], 'cliente_nome': row[1], 'cliente_telefone': row[2], 'data_hora': row[3], 'status': row[4], 'total': row[5], 'forma_pagamento': row[6], 'observacao': row[7]})
    conn.close()
    return jsonify(pedidos)

@app.route('/api/admin/pedido/<int:id>')
def detalhe_pedido(id):
    conn = get_db()
    c = conn.cursor()
    c.execute('SELECT * FROM pedidos WHERE id = ?', (id,))
    row = c.fetchone()
    pedido = {'id': row[0], 'cliente_nome': row[1], 'cliente_telefone': row[2], 'data_hora': row[3], 'status': row[4], 'total': row[5], 'forma_pagamento': row[6], 'observacao': row[7]}
    c.execute('''SELECT ip.*, p.nome FROM itens_pedido ip JOIN produtos p ON ip.produto_id = p.id WHERE ip.pedido_id = ?''', (id,))
    pedido['itens'] = []
    for r in c.fetchall():
        pedido['itens'].append({'id': r[0], 'pedido_id': r[1], 'produto_id': r[2], 'quantidade': r[3], 'preco_unitario': r[4], 'nome': r[5]})
    conn.close()
    return jsonify(pedido)

@app.route('/api/admin/pedido/<int:id>/status', methods=['PUT'])
def atualizar_status_pedido(id):
    dados = request.json
    conn = get_db()
    c = conn.cursor()
    c.execute('UPDATE pedidos SET status = ? WHERE id = ?', (dados['status'], id))
    conn.commit()
    conn.close()
    return jsonify({'status': 'ok'})

@app.route('/api/admin/caixa')
def ver_caixa():
    conn = get_db()
    c = conn.cursor()
    c.execute('SELECT * FROM caixa ORDER BY data_hora DESC LIMIT 100')
    movimentos = []
    for row in c.fetchall():
        movimentos.append({'id': row[0], 'tipo': row[1], 'valor': row[2], 'descricao': row[3], 'data_hora': row[4]})
    conn.close()
    return jsonify(movimentos)

@app.route('/api/admin/dashboard')
def dashboard():
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT COALESCE(SUM(total), 0) FROM pedidos WHERE date(data_hora) = date('now')")
    vendas_hoje = c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM pedidos WHERE date(data_hora) = date('now')")
    qtd_pedidos = c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM produtos WHERE estoque_atual <= estoque_minimo")
    alertas_estoque = c.fetchone()[0]
    conn.close()
    return jsonify({'vendas_hoje': vendas_hoje, 'qtd_pedidos': qtd_pedidos, 'alertas_estoque': alertas_estoque})

# ============ API FRANGO ASSADO ============
@app.route('/api/frango/vagas')
def frango_vagas():
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT estoque_atual FROM produtos WHERE categoria='Frango Assado' AND disponivel=1 LIMIT 1")
    row = c.fetchone()
    vagas = row[0] if row else 0
    conn.close()
    return jsonify({'total_vagas': vagas, 'vendidos': 0})

@app.route('/api/frango/encomendar', methods=['POST'])
def frango_encomendar():
    dados = request.json
    conn = get_db()
    c = conn.cursor()
    total = dados['valor']
    c.execute('''INSERT INTO pedidos (cliente_nome, cliente_telefone, total, forma_pagamento, observacao, status) VALUES (?,?,?,?,?,?)''',
              (dados['nome'], dados['telefone'], total, 'Pix', f"🍗 ENCOMENDA FRANGO - {dados.get('observacao', '')}", 'encomenda'))
    pedido_id = c.lastrowid
    c.execute("SELECT id FROM produtos WHERE categoria='Frango Assado' LIMIT 1")
    frango_id = c.fetchone()[0]
    c.execute('INSERT INTO itens_pedido (pedido_id, produto_id, quantidade, preco_unitario) VALUES (?,?,?,?)', (pedido_id, frango_id, dados['quantidade'], 45.00))
    c.execute('UPDATE produtos SET estoque_atual = estoque_atual - ? WHERE id = ?', (dados['quantidade'], frango_id))
    c.execute('INSERT INTO caixa (tipo, valor, descricao) VALUES (?,?,?)', ('entrada', total, f'🍗 Encomenda Frango #{pedido_id}'))
    conn.commit()
    conn.close()
    return jsonify({'status': 'ok', 'encomenda_id': pedido_id})

# ============ API VENDA RÁPIDA (PDV) ============
@app.route('/api/venda-rapida', methods=['POST'])
def venda_rapida():
    dados = request.json
    conn = get_db()
    c = conn.cursor()
    itens = dados['itens']
    total = sum(item['preco'] * item['quantidade'] for item in itens)
    c.execute('''INSERT INTO pedidos (cliente_nome, cliente_telefone, total, forma_pagamento, observacao, status) VALUES (?,?,?,?,?,?)''',
              (dados.get('cliente', 'Balcão'), dados.get('telefone', ''), total, dados.get('pagamento', 'Dinheiro'), dados.get('observacao', ''), 'venda_direta'))
    pedido_id = c.lastrowid
    for item in itens:
        c.execute('INSERT INTO itens_pedido (pedido_id, produto_id, quantidade, preco_unitario) VALUES (?,?,?,?)', (pedido_id, item['id'], item['quantidade'], item['preco']))
        c.execute('UPDATE produtos SET estoque_atual = estoque_atual - ? WHERE id = ?', (item['quantidade'], item['id']))
    c.execute('INSERT INTO caixa (tipo, valor, descricao) VALUES (?,?,?)', ('entrada', total, f'💰 Venda direta #{pedido_id}'))
    conn.commit()
    conn.close()
    return jsonify({'status': 'ok', 'pedido_id': pedido_id, 'total': total})

# ============ IMPRESSÃO COM TROCO E ENDEREÇO ============
@app.route('/api/imprimir/pedido/<int:id>')
def imprimir_pedido(id):
    conn = get_db()
    c = conn.cursor()
    c.execute('SELECT * FROM pedidos WHERE id = ?', (id,))
    row = c.fetchone()
    c.execute('''SELECT ip.*, p.nome FROM itens_pedido ip JOIN produtos p ON ip.produto_id = p.id WHERE ip.pedido_id = ?''', (id,))
    itens = [{'qtd': r[3], 'preco': r[4], 'nome': r[5]} for r in c.fetchall()]
    conn.close()
    
    total = row[5] or 0
    pagamento = row[6] or 'Dinheiro'
    obs = row[7] or ''
    cliente = row[1] or 'Balcão'
    tel = row[2] or ''
    
    # Extrai endereço e troco da observação
    endereco = ''
    troco_info = ''
    obs_limpa = obs
    
    if '📍' in obs:
        partes = obs.split('|')
        for p in partes:
            p = p.strip()
            if p.startswith('📍'):
                endereco = p.replace('📍', '').strip()
            elif p.startswith('💵Troco:'):
                troco_info = p.strip()
        obs_limpa = ''
    
    texto = f"""
{cliente}
{'='*32}
PEDIDO #{row[0]}
{row[3]}
{'='*32}
CLIENTE: {cliente}
TEL: {tel or 'Nao informado'}
"""
    if endereco:
        texto += f"END: {endereco}\n"
    
    texto += f"""{'='*32}
ITENS:
{chr(10).join(f'{i["qtd"]:>2}x {i["nome"][:20]:<20} R${i["preco"]*i["qtd"]:.2f}' for i in itens)}
{'='*32}
TOTAL: R${total:.2f}
PAG: {pagamento}
"""
    
    if troco_info:
        texto += f"{troco_info}\n"
    elif pagamento == 'Dinheiro':
        texto += "(Calcule o troco)\n"
    
    texto += f"{'='*32}\n"
    texto += "Obrigado pela preferencia!\n\n"

    
    return texto, 200, {'Content-Type': 'text/plain; charset=utf-8'}

# ============ API CONFIGURAÇÕES ============
@app.route('/api/admin/config', methods=['PUT'])
def salvar_config():
    dados = request.json
    conn = get_db()
    c = conn.cursor()
    c.execute('UPDATE config SET taxa_entrega=?, telefone_whatsapp=?, nome_loja=? WHERE id=1',
              (dados.get('taxa_entrega', 7), dados.get('telefone_whatsapp', '5551991730171'), dados.get('nome_loja', 'Lancheria do Mateus')))
    conn.commit()
    conn.close()
    return jsonify({'status': 'ok'})

# ============ API STATUS DO PEDIDO (CLIENTE) ============
@app.route('/api/pedido/<int:id>/status')
def api_status_pedido_cliente(id):
    """Retorna o status do pedido para o cliente acompanhar"""
    conn = get_db()
    c = conn.cursor()
    c.execute('SELECT * FROM pedidos WHERE id = ?', (id,))
    row = c.fetchone()
    
    if not row:
        return jsonify({'erro': 'Pedido não encontrado'}), 404
    
    pedido = {
        'id': row[0], 'cliente_nome': row[1], 'cliente_telefone': row[2],
        'data_hora': row[3], 'status': row[4], 'total': row[5],
        'forma_pagamento': row[6], 'observacao': row[7]
    }
    
    c.execute('''SELECT ip.*, p.nome FROM itens_pedido ip 
                 JOIN produtos p ON ip.produto_id = p.id 
                 WHERE ip.pedido_id = ?''', (id,))
    pedido['itens'] = [{'quantidade': r[3], 'preco_unitario': r[4], 'nome': r[5]} for r in c.fetchall()]
    
    conn.close()
    return jsonify(pedido)

@app.route('/pedido/<int:id>')
def pagina_status_pedido(id):
    """Página pública de acompanhamento do pedido"""
    return send_from_directory('../frontend/publico', 'status.html')

    # ============ API PEDIDOS DO CLIENTE ============
@app.route('/api/pedidos/cliente/<telefone>')
def pedidos_por_telefone(telefone):
    """Retorna todos os pedidos de um telefone"""
    conn = get_db()
    c = conn.cursor()
    c.execute('SELECT * FROM pedidos WHERE cliente_telefone = ? ORDER BY data_hora DESC LIMIT 20', (telefone,))
    pedidos = []
    for row in c.fetchall():
        pedidos.append({
            'id': row[0], 'cliente_nome': row[1], 'cliente_telefone': row[2],
            'data_hora': row[3], 'status': row[4], 'total': row[5],
            'forma_pagamento': row[6], 'observacao': row[7]
        })
    conn.close()
    return jsonify(pedidos)

# ============ PÁGINAS ============
@app.route('/')
def cardapio():
    return send_from_directory('../frontend/publico', 'index.html')

@app.route('/frango.html')
def pagina_frango():
    return send_from_directory('../frontend/publico', 'frango.html')

@app.route('/admin')
def admin_login():
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'frontend', 'admin')
    return send_from_directory(p, 'login.html')

@app.route('/admin/dashboard')
def admin_dashboard_page():
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'frontend', 'admin')
    return send_from_directory(p, 'dashboard.html')

@app.route('/admin/produtos')
def admin_produtos_page():
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'frontend', 'admin')
    return send_from_directory(p, 'produtos.html')

@app.route('/admin/estoque')
def admin_estoque_page():
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'frontend', 'admin')
    return send_from_directory(p, 'estoque.html')

@app.route('/admin/pedidos')
def admin_pedidos_page():
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'frontend', 'admin')
    return send_from_directory(p, 'pedidos.html')

@app.route('/admin/caixa')
def admin_caixa_page():
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'frontend', 'admin')
    return send_from_directory(p, 'caixa.html')

@app.route('/admin/venda-rapida')
def admin_venda_rapida():
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'frontend', 'admin')
    return send_from_directory(p, 'venda-rapida.html')

@app.route('/admin/config')
def admin_config_page():
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'frontend', 'admin')
    return send_from_directory(p, 'config.html')

@app.route('/static/<path:filename>')
def static_files(filename):
    return send_from_directory('../frontend/publico', filename)

if __name__ == '__main__':
    import os
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)