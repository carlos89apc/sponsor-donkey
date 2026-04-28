from flask import Flask, render_template, request, redirect, flash
from google.cloud import storage
import os
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = "1234"
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
app.config["UPLOAD_FOLDER"] = os.path.join(BASE_DIR, "static", "uploads")
BUCKET_NAME = "m66908ccproj01-bucket"
os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

utilizadores = []
burros = []
patrocinios = []
atividades = []

usuario_atual = None
@app.context_processor
def inject_usuario():
    return dict(usuario=usuario_atual)



@app.route("/")
def home():
    return render_template("core/index.html")

@app.route("/users")
def lista_utilizadores():
    return render_template("admin/utilizadores.html", utilizadores=utilizadores)

@app.route("/users/new", methods=["GET", "POST"])
def novo_utilizador():
    if request.method == "POST":
        nome = request.form["nome"]
        email = request.form["email"]
        perfil = request.form["perfil"]
        password = request.form["password"]

        novo_id = len(utilizadores) + 1

        utilizadores.append({
            "id": novo_id,
            "nome": nome,
            "email": email,
            "perfil": perfil,
            "password": password 
        })

        flash("Conta criada com sucesso! Já pode iniciar sessão.")
        return redirect("/")

    return render_template("auth/novo_utilizador.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    global usuario_atual

    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]

        usuario = next(
            (u for u in utilizadores if u["email"] == email and u["password"] == password),
            None
        )

        if usuario:
            usuario_atual = usuario
            return redirect("/dashboard")
        else:
            return render_template("auth/login.html", erro="Email ou password incorretos.")

    return render_template("auth/login.html")


@app.route("/logout")
def logout():
    global usuario_atual
    usuario_atual = None
    return redirect("/")

@app.route("/donkeys")
def lista_burros():
    return render_template("burros/lista_burros.html", burros=burros)

@app.route("/dashboard")
def dashboard():
    if not usuario_atual:
        return redirect("/")

    if usuario_atual["perfil"] == "produtor":
        return render_template("produtor/produtor.html", usuario=usuario_atual)

    if usuario_atual["perfil"] == "patrocinador":
        return render_template("patrocinador/patrocinador.html", usuario=usuario_atual)

    return redirect("/")

@app.route("/donkeys/new", methods=["GET", "POST"])
def novo_burro():
    global burros

    if not usuario_atual:
        return redirect("/login")

    if usuario_atual["perfil"] != "produtor":
        return "Apenas produtores podem registar burros."

    if request.method == "POST":
        nome = request.form["nome"]
        descricao = request.form["descricao"]
        idade = request.form["idade"]

        novo_id = len(burros) + 1

        burros.append({
            "id": novo_id,
            "nome": nome,
            "descricao": descricao,
            "idade": idade,
            "produtor_id": usuario_atual["id"],
            "produtor_nome": usuario_atual["nome"]
        })

        return redirect("/donkeys")

    return render_template("burros/novo_burros.html", usuario=usuario_atual)


@app.route("/donkey/<int:burro_id>")
def detalhe_burro(burro_id):
    burro = next((b for b in burros if b["id"] == burro_id), None)

    atividades_burro = [
        a for a in atividades if a["burro_id"] == burro_id
    ]

    return render_template(
        "burros/detalhe_burros.html",
        burro=burro,
        atividades=atividades_burro
    )



@app.route("/posts/new/<int:burro_id>", methods=["GET", "POST"])
def nova_atividade(burro_id):
    global atividades

    if not usuario_atual:
        return redirect("/login")

    if usuario_atual["perfil"] != "produtor":
        return "Apenas produtores podem criar atividades."

    burro = next((b for b in burros if b["id"] == burro_id), None)

    if request.method == "POST":
        texto = request.form["texto"]
        imagem = request.files.get("imagen")

        nome_imagem = None

        if imagem and imagem.filename != "":
            nome_imagem_seguro = secure_filename(imagem.filename)

            client = storage.Client()
            bucket = client.bucket(BUCKET_NAME)

            blob = bucket.blob(nome_imagem_seguro)
            blob.upload_from_file(imagem, content_type=imagem.content_type)

            nome_imagem = blob.public_url

        nova_id = len(atividades) + 1

        atividades.append({
            "id": nova_id,
            "burro_id": burro_id,
            "texto": texto,
            "imagem": nome_imagem,
            "produtor_id": usuario_atual["id"]
        })

        return redirect(f"/donkey/{burro_id}")

    return render_template("atividades/nova_atividade.html", burro=burro)
    
@app.route("/sponsor/<int:burro_id>", methods=["POST"])
def patrocinar(burro_id):
    global patrocinios

    if not usuario_atual:
        return redirect("/login")

    existente = next(
        (p for p in patrocinios 
         if p["user_id"] == usuario_atual["id"] and p["burro_id"] == burro_id),
        None
    )

    if existente:
        flash("⚠️ Já patrocinaste este burro.")
    else:
        patrocinios.append({
            "user_id": usuario_atual["id"],
            "burro_id": burro_id
        })
        flash("❤️ Patrocínio realizado com sucesso!")

    return redirect("/sponsorships")
    
@app.route("/sponsorships")
def meus_patrocinios():
    if not usuario_atual:
        return redirect("/login")

    if usuario_atual["perfil"] != "patrocinador":
        return "Apenas patrocinadores podem ver esta página."

    burros_patrocinados = []

    for p in patrocinios:
        if p["user_id"] == usuario_atual["id"]:
            burro = next((b for b in burros if b["id"] == p["burro_id"]), None)
            if burro:
                burros_patrocinados.append(burro)

    return render_template("patrocinador/meus_patrocinios.html", burros=burros_patrocinados)

@app.route("/noticias/<int:burro_id>")
def noticias_patrocinador(burro_id):
    if not usuario_atual:
        return redirect("/login")

    if usuario_atual["perfil"] != "patrocinador":
        return "Apenas patrocinadores podem gerar notícias."

    burro = next((b for b in burros if b["id"] == burro_id), None)

    atividades_burro = [
        a for a in atividades if a["burro_id"] == burro_id
    ]

    return render_template(
        "patrocinador/noticias.html",
        usuario=usuario_atual,
        burro=burro,
        atividades=atividades_burro
    )
@app.route("/enviar_noticia/<int:burro_id>", methods=["POST"])
def enviar_noticia(burro_id):
    flash("📩 Notícia enviada com sucesso! Esta ação foi simulada.")
    return redirect(f"/noticias/{burro_id}")

if __name__ == "__main__":
    app.run(debug=True)