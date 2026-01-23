from flask import Flask, render_template, request, redirect, url_for, flash
from flask_login import LoginManager, login_user, login_required, logout_user, current_user
from models import db, Usuario, Protocolo
from datetime import datetime
import hashlib
import re
from werkzeug.security import generate_password_hash, check_password_hash
import pandas as pd 
from sqlalchemy import func
from collections import Counter
from sqlalchemy import or_
import pandas as pd
from flask import send_file
from io import BytesIO
from blueprint.gestR import gestao_bp
import time

app = Flask(__name__)
app.config['SECRET_KEY'] = 'sua-chave-secreta-aqui'  # Altere para produção!
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///protocolos.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'
#_____REGISTRANDOBLUEPRINT___________
app.register_blueprint(gestao_bp)




@login_manager.user_loader
def load_user(user_id):
    return db.session.get(Usuario, int(user_id))

def gerar_protocolo(nf, cpf, data):
    """Gera número de protocolo único"""
    dados = f"{nf}{cpf}{data.strftime('%Y%m%d%H%M%S')}"
    hash_obj = hashlib.md5(dados.encode())
    return hash_obj.hexdigest()[:10].upper()
#-----------------------rotas pub____________
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        senha = request.form['senha']
        
        usuario = Usuario.query.filter_by(email=email).first()
        
        if usuario and check_password_hash(usuario.senha, senha):  # Em produção, verificar hash!
            if usuario.autorizado or usuario.is_gestor:
                login_user(usuario)
                if usuario.is_gestor:
                    return redirect(url_for('gestao.painel_gestao'))
                else:
                    return redirect(url_for('painel_usuario'))
            else:
                flash('Aguarde autorização da gestão!', 'warning')
        else:
            flash('Email ou senha incorretos!', 'error')
    
    return render_template('login.html')

@app.route('/cadastro', methods=['GET', 'POST'])
def cadastro():
    if request.method == 'POST':
        # Obter os dados do formulário
        email = request.form.get('email', '').strip()
        senha = request.form.get('senha', '').strip()
        confirmar_senha = request.form.get('confirmar_senha', '').strip()
        cpf = request.form.get('cpf', '').strip()
        plataforma = request.form.get('plataforma', '').strip()
        outra_plataforma = request.form.get('outra_plataforma', '').strip()
        termos = request.form.get('termos')
        
        # Lista para armazenar erros
        erros = []
        
        # Validação de email
        if not email:
            erros.append('Email é obrigatório.')
        elif not re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', email):
            erros.append('Email inválido.')
        
        # Validação de senha
        if not senha:
            erros.append('Senha é obrigatória.')
        elif len(senha) < 6:
            erros.append('A senha deve ter no mínimo 6 caracteres.')
        
        # Validação de confirmação de senha
        if not confirmar_senha:
            erros.append('Confirmação de senha é obrigatória.')
        elif senha != confirmar_senha:
            erros.append('As senhas não coincidem.')
        
        # Validação de CPF
        if not cpf:
            erros.append('CPF é obrigatório.')
        else:
            # Remover caracteres não numéricos
            cpf_numeros = re.sub(r'\D', '', cpf)
            if len(cpf_numeros) != 11:
                erros.append('CPF deve conter 11 dígitos.')
            elif not cpf_numeros.isdigit():
                erros.append('CPF deve conter apenas números.')
            else:
                # Validar CPF (algoritmo de validação)
                if not validar_cpf(cpf_numeros):
                    erros.append('CPF inválido.')
        
        # Validação de plataforma
        if not plataforma:
            erros.append('Plataforma é obrigatória.')
        elif plataforma == 'Outro' and not outra_plataforma:
            erros.append('Por favor, especifique a plataforma.')
        
        # Validação de termos
        if not termos:
            erros.append('Você deve aceitar os termos de uso.')
        
        # Se houver erros, retornar para o formulário com mensagens
        if erros:
            for erro in erros:
                flash(erro, 'error')
            # Manter os dados preenchidos para não perder o que o usuário digitou
            return render_template('cadastro.html',
                                 email=email,
                                 cpf=cpf,
                                 plataforma=plataforma,
                                 outra_plataforma=outra_plataforma,
                                 termos=termos)
        
        # Formatar CPF para armazenar apenas números
        cpf_formatado = re.sub(r'\D', '', cpf)
        
        # Verificar se email já existe
        if Usuario.query.filter_by(email=email).first():
            flash('Email já cadastrado!', 'error')
            return render_template('cadastro.html',
                                 email=email,
                                 cpf=cpf,
                                 plataforma=plataforma,
                                 outra_plataforma=outra_plataforma,
                                 termos=termos)
        
        # Verificar se CPF já existe
        if Usuario.query.filter_by(cpf=cpf_formatado).first():
            flash('CPF já cadastrado!', 'error')
            return render_template('cadastro.html',
                                 email=email,
                                 cpf=cpf,
                                 plataforma=plataforma,
                                 outra_plataforma=outra_plataforma,
                                 termos=termos)
        
        # Se plataforma for "Outro", usar o valor do campo "outra_plataforma"
        plataforma_final = outra_plataforma if plataforma == 'Outro' else plataforma
        
        # Criar hash da senha (IMPORTANTE: nunca armazenar senhas em texto puro!)
        senha_hash = generate_password_hash(senha)
        
        # Criar novo usuário
        novo_usuario = Usuario(
            email=email,
            senha=senha_hash,  # Usar hash da senha
            cpf=cpf_formatado,
            plataforma=plataforma_final,
            autorizado=False,
            is_gestor=False
        )
        
        # Adicionar ao banco de dados
        try:
            db.session.add(novo_usuario)
            db.session.commit()
            flash('Cadastro realizado com sucesso! Aguarde autorização da gestão.', 'success')
            return redirect(url_for('login'))
        except Exception as e:
            db.session.rollback()
            flash(f'Erro ao cadastrar: {str(e)}', 'error')
            return render_template('cadastro.html',
                                 email=email,
                                 cpf=cpf,
                                 plataforma=plataforma,
                                 outra_plataforma=outra_plataforma,
                                 termos=termos)
    
    # Método GET - mostrar formulário vazio
    return render_template('cadastro.html')
#________________________________

# Função para validar CPF (algoritmo brasileiro)
def validar_cpf(cpf):
    # Verificar se tem 11 dígitos
    if len(cpf) != 11:
        return False
    
    # Verificar se todos os dígitos são iguais (ex: 111.111.111-11)
    if cpf == cpf[0] * 11:
        return False
    
    # Calcular primeiro dígito verificador
    soma = 0
    for i in range(9):
        soma += int(cpf[i]) * (10 - i)
    resto = soma % 11
    digito1 = 0 if resto < 2 else 11 - resto
    
    # Verificar primeiro dígito
    if digito1 != int(cpf[9]):
        return False
    
    # Calcular segundo dígito verificador
    soma = 0
    for i in range(10):
        soma += int(cpf[i]) * (11 - i)
    resto = soma % 11
    digito2 = 0 if resto < 2 else 11 - resto
    
    # Verificar segundo dígito
    if digito2 != int(cpf[10]):
        return False
    
    return True

# Rotas de Usuário
@app.route('/painel_usuario')
@login_required
def painel_usuario():
    if current_user.is_gestor:
        return redirect(url_for('painel_gestao'))
    
    if not current_user.autorizado:
        flash('Aguarde autorização da gestão!', 'warning')
        return redirect(url_for('logout'))
    
    nf = request.args.get('nf', ''). strip()
    nome = request.args.get('nome', '').strip()

    plataforma = current_user.plataforma

    query = Protocolo.query.filter_by(
        usuario_id=current_user.id,
        plataforma=plataforma
    )
    if nf:
        query = query.filter(Protocolo.nf.ilike(f'%{nf}%'))
    
    if nome:
        query = query.filter(Protocolo.nome.ilike(f'%{nome}%'))
    
    if plataforma:
        query = query.filter(Protocolo.plataforma == plataforma)
    protocolos = query.order_by(Protocolo.data.desc()).all()

    return render_template('painel_usuario.html', protocolos=protocolos)

@app.route('/criar_protocolo', methods=['GET', 'POST'])
@login_required
def criar_protocolo():
    if current_user.is_gestor or not current_user.autorizado:
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        nf = request.form['nf']
        nome = request.form['nome']
        problema = request.form['problema']
        cpf = request.form['cpf']
        protocolo_numero = gerar_protocolo(nf, current_user.cpf, datetime.utcnow())
        
        novo_protocolo = Protocolo(
            numero=protocolo_numero,
            cpf=cpf,
            nf=nf,
            nome=nome,
            problema=problema,
            usuario_id=current_user.id,
            plataforma=current_user.plataforma
        )
        
        db.session.add(novo_protocolo)
        db.session.commit()
        
        flash(f'Protocolo criado! Número: {protocolo_numero}', 'success')
        return redirect(url_for('painel_usuario'))
    
    return render_template('criar_protocolo.html')

@app.route("/import", methods=['GET', 'POST'])
@login_required
def importar_protocolos():
    if not current_user.is_gestor:
        return redirect(url_for("index"))

    if request.method == "POST":
        try:
            file = request.files.get("arquivo")

            if not file or file.filename == "":
                flash("Nenhum arquivo enviado", "danger")
                return redirect(request.url)

            start_time_init = time.time()
            drop_protocol_numbers = {n for (n,) in db.session.query(Protocolo.numero).all()}
            print(f"Protocolos existentes carregados em {time.time() - start_time_init:.2f} segundos.")

            start_time = time.time()
            txt_file_chunks = pd.read_csv(
                file,
                chunksize=20000,
                encoding="latin-1",
                sep=";",
                engine="c",
                dtype={
                    "numero": str,
                    "cpf": str,
                    "nf": str,
                    "nome": str,
                    "data": str,
                    "problema": str,
                    "plataforma": str,
                },
            )
            print(f"Arquivo lido em {time.time() - start_time:.2f} segundos.")

            start_time = time.time()
            list_chunks = [txt_file for txt_file in txt_file_chunks]
            print(f"Chunks processados em {time.time() - start_time:.2f} segundos.")

            start_time = time.time()
            df_chunks = pd.concat(
                list_chunks,
                ignore_index=True,
            )
            print(f"Chunks concatenados em {time.time() - start_time:.2f} segundos.")

            start_time = time.time()
            df_chunks = df_chunks.drop_duplicates(subset=["numero"])
            df_chunks = df_chunks[~df_chunks["numero"].isin(drop_protocol_numbers)]
            drop_protocol_numbers.update(df_chunks["numero"].tolist())
            print(f"Protocolos duplicados removidos em {time.time() - start_time:.2f} segundos.")
            if df_chunks.empty:
                flash("Nenhum protocolo novo para importar.", "info")
                print(f"Importação finalizada em {time.time() - start_time_init:.2f} segundos.")
                return redirect(url_for("gestao.painel_gestao"))

            start_time = time.time()
            bulk_protocols = [
                {
                    "numero": num,
                    "cpf": cpf,
                    "nf": nf,
                    "nome": name,
                    "data": datetime.strptime(f"{data}:00", "%d/%m/%Y %H:%M:%S"),
                    "problema": issue,
                    "plataforma": plataform,
                    "usuario_id": current_user.id,
                }
                for num, cpf, nf, name, data, issue, plataform in zip(
                    df_chunks["numero"],
                    df_chunks["cpf"],
                    df_chunks["nf"],
                    df_chunks["nome"],
                    df_chunks["data"],
                    df_chunks["problema"],
                    df_chunks["plataforma"],
                )
            ]
            print(f"Objetos criados em {time.time() - start_time:.2f} segundos.")
            start_time = time.time()
            db.session.bulk_insert_mappings(Protocolo, bulk_protocols)
            db.session.commit()
            print(f"Protocolos salvos no banco em {time.time() - start_time:.2f} segundos.")
            flash(f"{len(bulk_protocols)} protocolos importados com sucesso!", "success")
            print(f"Importação finalizada em {time.time() - start_time_init:.2f} segundos.")
            return redirect(url_for("gestao.painel_gestao"))

        except Exception as e:
            db.session.rollback()
            print(str(e))
            flash(f"Erro ao importar protocolos: {str(e)}", "danger")
            return redirect(request.url)

    return render_template("import.html")


#----------------rotas de gestão-----------------!
#LIMPAS

#__________rotas gestão protocolos_________#

        
@app.route('/ver_protocolo/<int:protocolo_id>')
def ver_protocolo(protocolo_id):
    if not current_user.is_gestor:
        return redirect(url_for('index'))
    
    protocolo = Protocolo.query.get(protocolo_id)
    
    return redirect(url_for('ver_protocolo.html', protocolo=protocolo))

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))

# Criar banco de dados
with app.app_context():
    db.create_all()
    # Criar gestor padrão se não existir
    if not Usuario.query.filter_by(email='gestor@email.com').first():
        gestor = Usuario(
            email='gestor@email.com',  # Altere na primeira execução!
            senha=generate_password_hash('123456'),
            plataforma='Sistema',
            cpf='123123123',
            autorizado=True,
            is_gestor=True
        )
        db.session.add(gestor)
        db.session.commit()

if __name__ == '__main__':
    app.run(debug=True)