import os
import json
import base64
import requests
from flask import Flask, request, jsonify
from flask_cors import CORS
from PIL import Image
from io import BytesIO

# Configurações Face++
API_KEY = "OUTmMmgnd1NZh3QIDYvqAZvD3Rv4cJjS"
API_SECRET = "TTvZC61AT3b71riYHtspWvU7CrYaNo7k"
FACESET_ID = "ChamadaAlunos"
ARQUIVO_MAPA = "alunos_tokens.json"

app = Flask(__name__)
# Habilita o CORS para permitir que o frontend (em outro domínio) acesse o backend
CORS(app)

# Variável global para armazenar os tokens dos alunos
alunos_tokens = {}

# Funções auxiliares
def salvar_tokens():
    with open(ARQUIVO_MAPA, "w") as f:
        json.dump(alunos_tokens, f)

def carregar_tokens():
    global alunos_tokens
    if os.path.exists(ARQUIVO_MAPA):
        with open(ARQUIVO_MAPA, "r") as f:
            alunos_tokens = json.load(f)
    else:
        alunos_tokens = {}

@app.route('/cadastrar_alunos', methods=['GET'])
def cadastrar_alunos():
    carregar_tokens()
    pasta = os.path.join(os.path.dirname(__file__), "alunos")

    if not os.path.exists(pasta):
        return jsonify({"status": "error", "message": "❌ Pasta 'alunos' não encontrada."}), 404

    arquivos = os.listdir(pasta)
    if not arquivos:
        return jsonify({"status": "warning", "message": "⚠️ Nenhuma foto encontrada na pasta 'alunos'."}), 200

    log_messages = []
    for foto in arquivos:
        nome = os.path.splitext(foto)[0]
        caminho = os.path.join(pasta, foto)

        with open(caminho, "rb") as f:
            detect_url = "https://api-us.faceplusplus.com/facepp/v3/detect"
            detect_response = requests.post(
                detect_url,
                files={"image_file": f},
                data={"api_key": API_KEY, "api_secret": API_SECRET}
            ).json()

        if detect_response.get("faces"):
            face_token = detect_response["faces"][0]["face_token"]
            alunos_tokens[face_token] = nome

            addface_url = "https://api-us.faceplusplus.com/facepp/v3/faceset/addface"
            requests.post(addface_url, data={
                "api_key": API_KEY,
                "api_secret": API_SECRET,
                "outer_id": FACESET_ID,
                "face_tokens": face_token
            })
            log_messages.append(f"✅ {nome} cadastrado com sucesso.")
        else:
            log_messages.append(f"❌ Nenhum rosto detectado em {foto}")

    salvar_tokens()
    return jsonify({"status": "success", "message": "Cadastro concluído.", "log": log_messages}), 200


@app.route('/chamada_webcam', methods=['POST'])
def chamada_webcam():
    carregar_tokens()

    # Recebe a imagem do frontend
    data = request.get_json()
    image_data_base64 = data.get('image_data').split(',')[1] # Remove o cabeçalho 'data:image/jpeg;base64,'
    image_data_bytes = base64.b64decode(image_data_base64)
    image_stream = BytesIO(image_data_bytes)

    # Envia a imagem para a API Face++ para busca
    search_url = "https://api-us.faceplusplus.com/facepp/v3/search"
    response = requests.post(
        search_url,
        files={"image_file": image_stream},
        data={"api_key": API_KEY, "api_secret": API_SECRET, "outer_id": FACESET_ID}
    ).json()

    if response.get("results"):
        aluno = response["results"][0]
        if aluno["confidence"] > 80:
            token = aluno["face_token"]
            nome = alunos_tokens.get(token, "Desconhecido")
            return jsonify({"status": "presente", "nome": nome, "confidence": aluno["confidence"]})
        else:
            return jsonify({"status": "nao_identificado", "message": "Rosto detectado, mas não corresponde a nenhum aluno."})
    else:
        return jsonify({"status": "nao_detectado", "message": "Nenhum rosto detectado na imagem."})


if __name__ == '__main__':
    # Cria a pasta 'alunos' se não existir
    if not os.path.exists("alunos"):
        os.makedirs("alunos")
   
    app.run(host='0.0.0.0', port=5000)