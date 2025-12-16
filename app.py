import streamlit as st
import sqlite3
import pandas as pd
from datetime import datetime, timedelta
import os
import time
import hashlib

# --- CONFIGURAÇÃO INICIAL ---
PASTA_FOTOS = "fotos_comprovantes"
if not os.path.exists(PASTA_FOTOS):
    os.makedirs(PASTA_FOTOS)

# --- FUNÇÕES DE SEGURANÇA (HASH) ---
def make_hashes(password):
    return hashlib.sha256(str.encode(password)).hexdigest()

def check_hashes(password, hashed_text):
    if make_hashes(password) == hashed_text:
        return True
    return False

# --- FUNÇÕES DE BANCO DE DADOS (CRUD) ---
def init_db():
    conn = sqlite3.connect('controle_tv.db')
    c = conn.cursor()
    
    # Tabela de Movimentações
    c.execute('''
        CREATE TABLE IF NOT EXISTS movimentacoes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            colaborador TEXT,
            equipamento TEXT,
            data_saida TEXT,
            foto_saida TEXT,
            obs_saida TEXT,
            data_volta TEXT,
            foto_volta TEXT,
            obs_volta TEXT,
            status TEXT
        )
    ''')
    
    # Tabela de Usuários
    c.execute('''
        CREATE TABLE IF NOT EXISTS usuarios (
            username TEXT PRIMARY KEY,
            password TEXT,
            role TEXT
        )
    ''')
    
    # Criar ADMIN padrão se não existir
    c.execute('SELECT * FROM usuarios WHERE username = "admin"')
    if not c.fetchone():
        c.execute('INSERT INTO usuarios (username, password, role) VALUES (?, ?, ?)', 
                  ("admin", make_hashes("1234"), "admin"))
        
    conn.commit()
    conn.close()

# --- CREATE (Criar) ---
def salvar_movimentacao(colaborador, equipamento, foto_path, obs):
    conn = sqlite3.connect('controle_tv.db')
    c = conn.cursor()
    data_hora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    c.execute('''
        INSERT INTO movimentacoes (colaborador, equipamento, data_saida, foto_saida, obs_saida, status)
        VALUES (?, ?, ?, ?, ?, 'ABERTO')
    ''', (colaborador, equipamento, data_hora, foto_path, obs))
    conn.commit()
    conn.close()

# --- READ (Ler) ---
def listar_pendentes():
    conn = sqlite3.connect('controle_tv.db')
    df = pd.read_sql_query("SELECT id, colaborador, equipamento, data_saida FROM movimentacoes WHERE status = 'ABERTO'", conn)
    conn.close()
    return df

def listar_historico():
    conn = sqlite3.connect('controle_tv.db')
    df = pd.read_sql_query("SELECT * FROM movimentacoes ORDER BY id DESC", conn)
    conn.close()
    return df

def get_movimentacao_por_id(id_mov):
    conn = sqlite3.connect('controle_tv.db')
    df = pd.read_sql_query("SELECT * FROM movimentacoes WHERE id = ?", conn, params=(id_mov,))
    conn.close()
    return df

# --- UPDATE (Atualizar - Devolução e Edição) ---
def atualizar_devolucao(id_mov, foto_path, obs):
    conn = sqlite3.connect('controle_tv.db')
    c = conn.cursor()
    data_hora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    c.execute('''
        UPDATE movimentacoes 
        SET data_volta = ?, foto_volta = ?, obs_volta = ?, status = 'FECHADO'
        WHERE id = ?
    ''', (data_hora, foto_path, obs, id_mov))
    conn.commit()
    conn.close()

def update_movimentacao_completa(id_mov, colaborador, equipamento, obs_saida, obs_volta, status):
    """Função para Admin editar dados incorretos"""
    conn = sqlite3.connect('controle_tv.db')
    c = conn.cursor()
    c.execute('''
        UPDATE movimentacoes 
        SET colaborador = ?, equipamento = ?, obs_saida = ?, obs_volta = ?, status = ?
        WHERE id = ?
    ''', (colaborador, equipamento, obs_saida, obs_volta, status, id_mov))
    conn.commit()
    conn.close()

# --- DELETE (Excluir) ---
def delete_movimentacao(id_mov):
    conn = sqlite3.connect('controle_tv.db')
    c = conn.cursor()
    
    # Primeiro buscamos as fotos para apagar do disco
    c.execute("SELECT foto_saida, foto_volta FROM movimentacoes WHERE id = ?", (id_mov,))
    row = c.fetchone()
    
    if row:
        path_saida, path_volta = row
        if path_saida and os.path.exists(path_saida):
            try: os.remove(path_saida)
            except: pass
        if path_volta and os.path.exists(path_volta):
            try: os.remove(path_volta)
            except: pass

    # Apaga o registro do banco
    c.execute("DELETE FROM movimentacoes WHERE id = ?", (id_mov,))
    conn.commit()
    conn.close()

def limpar_dados_antigos():
    """Remove registros e fotos mais antigos que 30 dias."""
    conn = sqlite3.connect('controle_tv.db')
    c = conn.cursor()
    data_limite = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d %H:%M:%S")
    
    c.execute("SELECT id, foto_saida, foto_volta FROM movimentacoes WHERE data_saida < ?", (data_limite,))
    registros_velhos = c.fetchall()
    
    if registros_velhos:
        for row in registros_velhos:
            _, path_saida, path_volta = row
            if path_saida and os.path.exists(path_saida):
                try: os.remove(path_saida)
                except: pass
            if path_volta and os.path.exists(path_volta):
                try: os.remove(path_volta)
                except: pass

        c.execute("DELETE FROM movimentacoes WHERE data_saida < ?", (data_limite,))
        conn.commit()
    conn.close()

# --- FUNÇÕES DE USUÁRIO ---
def login_user(username, password):
    conn = sqlite3.connect('controle_tv.db')
    c = conn.cursor()
    c.execute('SELECT * FROM usuarios WHERE username = ?', (username,))
    data = c.fetchone()
    conn.close()
    if data:
        if check_hashes(password, data[1]):
            return data[2]
    return None

def add_user(username, password, role):
    conn = sqlite3.connect('controle_tv.db')
    c = conn.cursor()
    try:
        c.execute('INSERT INTO usuarios (username, password, role) VALUES (?, ?, ?)', 
                  (username, make_hashes(password), role))
        conn.commit()
        conn.close()
        return True
    except sqlite3.IntegrityError:
        conn.close()
        return False

def list_users():
    conn = sqlite3.connect('controle_tv.db')
    df = pd.read_sql_query("SELECT username, role FROM usuarios", conn)
    conn.close()
    return df

def delete_user(username):
    conn = sqlite3.connect('controle_tv.db')
    c = conn.cursor()
    c.execute("DELETE FROM usuarios WHERE username = ?", (username,))
    conn.commit()
    conn.close()

# --- INTERFACE STREAMLIT ---
st.set_page_config(page_title="Controle TV", layout="wide")
init_db()
limpar_dados_antigos()

# Sessão
if 'logged_in' not in st.session_state:
    st.session_state['logged_in'] = False
if 'username' not in st.session_state:
    st.session_state['username'] = ''
if 'role' not in st.session_state:
    st.session_state['role'] = ''

# --- TELA DE LOGIN ---
if not st.session_state['logged_in']:
    st.title("Acesso ao Sistema")
    col1, col2, col3 = st.columns([1,2,1])
    with col2:
        st.markdown("### Controle de Equipamentos")
        username_input = st.text_input("Usuário")
        password_input = st.text_input("Senha", type='password')
        
        if st.button("Entrar", type="primary"):
            role = login_user(username_input, password_input)
            if role:
                st.session_state['logged_in'] = True
                st.session_state['username'] = username_input
                st.session_state['role'] = role
                st.rerun()
            else:
                st.error("Dados inválidos.")

else:
    # --- ÁREA LOGADA ---
    # Barra lateral
    st.sidebar.markdown(f"**Usuário:** {st.session_state['username']}")
    st.sidebar.markdown(f"**Nível:** {st.session_state['role'].upper()}")
    
    if st.sidebar.button("Sair / Logout"):
        st.session_state['logged_in'] = False
        st.rerun()
    
    st.sidebar.markdown("---")
    
    opcoes_menu = ["Registrar Saída", "Registrar Devolução"]
    
    # Menu estendido para Admin
    if st.session_state['role'] == 'admin':
        opcoes_menu.append("Histórico Completo")
        opcoes_menu.append("Editar/Excluir Registros")
        opcoes_menu.append("Gerenciar Usuários")
    
    menu = st.sidebar.radio("Navegação", opcoes_menu)
    
    st.title("Controle de Equipamentos")

    # --- DASHBOARD (SÓ PARA ADMIN) ---
    if st.session_state['role'] == 'admin':
        df_aberto = listar_pendentes()
        total_abertos = len(df_aberto)
        
        col_kpi1, col_kpi2, col_kpi3 = st.columns(3)
        col_kpi1.metric("Equipamentos na Rua", total_abertos, delta="Atenção" if total_abertos > 0 else "Normal", delta_color="inverse")
        if total_abertos > 0:
            ultimo = df_aberto.iloc[-1]
            col_kpi2.metric("Última Saída", f"{ultimo['colaborador']}")
        else:
            col_kpi2.metric("Última Saída", "-")
        
        st.markdown("---")

    # --- 1. CREATE (SAÍDA) ---
    if menu == "Registrar Saída":
        st.subheader("Nova Saída")
        col1, col2 = st.columns(2)
        with col1:
            nome = st.text_input("Nome do Colaborador")
            
            # LISTA DE OPÇÕES
            opcoes_equipamentos = [
                "Câmera Sony XDCAM", "Kit Iluminação LED", "Mochilink", 
                "Microfone Lapela Kit", "Tripé Manfrotto", "Cabo HDMI", "Extensão de Energia"
            ]
            
            itens_selecionados = st.multiselect(
                "Selecione os Equipamentos (Checklist)", 
                opcoes_equipamentos
            )

        with col2:
            obs = st.text_area("Observações Iniciais")

        st.write("**Foto da Saída:**")
        foto = st.camera_input("Foto do equipamento")

        if st.button("Confirmar Saída", type="primary"):
            if nome and itens_selecionados and foto:
                equipamento_texto = ", ".join(itens_selecionados)
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                nome_arquivo = f"{PASTA_FOTOS}/saida_{timestamp}.jpg"
                
                with open(nome_arquivo, "wb") as f:
                    f.write(foto.getbuffer())
                
                salvar_movimentacao(nome, equipamento_texto, nome_arquivo, obs)
                
                st.success(f"Saída registrada para {nome}!")
                st.info(f"Itens: {equipamento_texto}")
                time.sleep(2)
                st.rerun()
            else:
                st.error("Preencha o nome, selecione itens e tire a foto.")

    # --- 2. UPDATE (DEVOLUÇÃO) ---
    elif menu == "Registrar Devolução":
        st.subheader("Devolução de Equipamento")
        df_pendentes = listar_pendentes()
        
        if df_pendentes.empty:
            st.info("Tudo certo! Não há equipamentos pendentes de devolução.")
        else:
            opcoes_pendentes = df_pendentes.apply(lambda x: f"{x['id']} - {x['colaborador']} | {x['equipamento']}", axis=1)
            escolha = st.selectbox("Selecione o empréstimo para dar baixa:", options=opcoes_pendentes)
            
            id_selecionado = int(escolha.split(" - ")[0])
            
            st.write("---")
            col_d1, col_d2 = st.columns(2)
            
            with col_d1:
                obs_volta = st.text_area("Observações na entrega (Danos, itens faltantes, etc)")
            
            with col_d2:
                st.write("**Foto da Devolução (Obrigatório)**")
                foto_volta = st.camera_input("Comprovante de entrega")
            
            if st.button("Confirmar Devolução", type="primary"):
                if foto_volta:
                    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    nome_arquivo_volta = f"{PASTA_FOTOS}/volta_{id_selecionado}_{timestamp}.jpg"
                    
                    with open(nome_arquivo_volta, "wb") as f:
                        f.write(foto_volta.getbuffer())
                    
                    atualizar_devolucao(id_selecionado, nome_arquivo_volta, obs_volta)
                    st.success("Devolução realizada com sucesso!")
                    time.sleep(2)
                    st.rerun()
                else:
                    st.warning("É obrigatório tirar uma foto para comprovar a devolução.")

    # --- 3. READ (HISTÓRICO) ---
    elif menu == "Histórico Completo":
        st.subheader("Histórico de Movimentações")
        df = listar_historico()
        
        # Botão de Download CSV
        @st.cache_data
        def convert_df(df):
            return df.to_csv(index=False).encode('utf-8')

        csv = convert_df(df)
        st.download_button(
            label="Baixar Relatório (CSV)",
            data=csv,
            file_name=f'historico_tv_{datetime.now().strftime("%d%m%Y")}.csv',
            mime='text/csv',
        )
        
        # Filtro
        filtro = st.text_input("Filtrar por nome ou equipamento:")
        if filtro:
            df = df[df['colaborador'].str.contains(filtro, case=False) | df['equipamento'].str.contains(filtro, case=False)]
            
        st.dataframe(df.drop(columns=['foto_saida', 'foto_volta']), use_container_width=True)

        st.write("---")
        st.write("**Visualizador de Comprovantes**")
        ids = df['id'].tolist()
        id_check = st.selectbox("Selecione ID para ver fotos:", ids) if ids else None
        
        if id_check:
            item = df[df['id'] == id_check].iloc[0]
            c1, c2 = st.columns(2)
            with c1:
                st.write("**Saída:**")
                if item['foto_saida'] and os.path.exists(item['foto_saida']): st.image(item['foto_saida'])
                else: st.warning("Sem foto.")
            with c2:
                st.write("**Devolução:**")
                if item['foto_volta'] and os.path.exists(item['foto_volta']): st.image(item['foto_volta'])
                elif item['status'] == 'ABERTO': st.info("Ainda em aberto.")
                else: st.warning("Sem foto.")

    # --- 4. UPDATE & DELETE (CRUD GERAL) ---
    elif menu == "Editar/Excluir Registros":
        st.subheader("Gerenciamento Avançado")
        st.warning("Cuidado: Alterações aqui impactam o banco de dados.")
        
        df = listar_historico()
        if df.empty:
            st.info("Sem registros.")
        else:
            lista_ids = df['id'].tolist()
            id_edit = st.selectbox("Selecione o ID para Editar/Excluir:", lista_ids)
            
            dados_atuais = get_movimentacao_por_id(id_edit)
            
            if not dados_atuais.empty:
                row = dados_atuais.iloc[0]
                
                with st.form("form_edicao"):
                    st.write(f"Editando ID: {id_edit}")
                    col_form1, col_form2 = st.columns(2)
                    
                    with col_form1:
                        novo_colab = st.text_input("Colaborador", value=row['colaborador'])
                        novo_equip = st.text_input("Equipamento(s)", value=row['equipamento'])
                        novo_status = st.selectbox("Status", ["ABERTO", "FECHADO"], index=0 if row['status']=="ABERTO" else 1)
                    
                    with col_form2:
                        nova_obs_saida = st.text_area("Obs Saída", value=row['obs_saida'] if row['obs_saida'] else "")
                        nova_obs_volta = st.text_area("Obs Volta", value=row['obs_volta'] if row['obs_volta'] else "")

                    submit_edit = st.form_submit_button("Salvar Alterações")
                    
                    if submit_edit:
                        update_movimentacao_completa(id_edit, novo_colab, novo_equip, nova_obs_saida, nova_obs_volta, novo_status)
                        st.success("Registro atualizado com sucesso!")
                        time.sleep(1)
                        st.rerun()

                st.write("---")
                st.subheader("Zona de Perigo")
                col_del1, col_del2 = st.columns([3, 1])
                with col_del1:
                    confirm_delete = st.checkbox(f"Tenho certeza que quero excluir o ID {id_edit}")
                with col_del2:
                    if st.button("Excluir Registro"):
                        if confirm_delete:
                            delete_movimentacao(id_edit)
                            st.success("Registro excluído.")
                            time.sleep(1)
                            st.rerun()
                        else:
                            st.error("Marque a caixa de confirmação.")

    # --- GERENCIAMENTO DE USUÁRIOS ---
    elif menu == "Gerenciar Usuários":
        st.subheader("Controle de Acessos")
        
        with st.expander("Cadastrar Novo Usuário", expanded=False):
            with st.form("novo_usuario"):
                new_user = st.text_input("Novo Usuário")
                new_pass = st.text_input("Senha", type="password")
                new_role = st.selectbox("Nível", ["user", "admin"])
                if st.form_submit_button("Criar"):
                    if add_user(new_user, new_pass, new_role):
                        st.success("Criado!")
                        st.rerun()
                    else: st.error("Erro: Usuário já existe.")

        st.write("### Usuários Existentes")
        users_df = list_users()
        
        for index, user_row in users_df.iterrows():
            c1, c2, c3 = st.columns([2, 2, 1])
            with c1: st.write(f"**{user_row['username']}**")
            with c2: st.write(f"Função: {user_row['role']}")
            with c3:
                if user_row['username'] != 'admin':
                    if st.button(f"Excluir", key=f"del_{user_row['username']}"):
                        delete_user(user_row['username'])
                        st.rerun()