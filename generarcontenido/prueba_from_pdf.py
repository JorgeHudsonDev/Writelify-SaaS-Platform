# Script legacy de pruebas (2023). Nuevo en 2026: la clave y la ruta del PDF se leen de variables de entorno.
# El código sin marcar es el original; los bloques entre [NUEVO 2026] y [FIN NUEVO 2026] se añadieron o cambiaron en 2026.
# [NUEVO 2026]
import os
import openai
import pypdf
import json
from langchain.vectorstores import Chroma
from langchain.chat_models import ChatOpenAI
from langchain.chains import RetrievalQA
from langchain.embeddings.openai import OpenAIEmbeddings

# [NUEVO 2026]
path = os.getenv("PRUEBA_PDF_PATH", "ejemplo.pdf")

# [NUEVO 2026]
claveapi = os.environ["OPENAI_API_KEY"]

modelo = "gpt-3.5-turbo"

#  QA template and general prompt
system_template = """Utilice las siguientes piezas de contexto para responder a la pregunta de los usuarios.
Si no sabe la respuesta, simplemente diga que no sabe, no intente inventar una respuesta.
----------------
{context}"""
prompt = f"Utilice las siguientes piezas de contexto para responder a la pregunta de los usuarios.\nSi no sabe la respuesta, simplemente diga que no sabe, no intente inventar una respuesta.\n----------------\n"

# Procesado de documentos
def split_pdf(fpath, chunk_chars=2000, overlap=50):
    # Preprocesar el PDF en fragmentos
    pdfReader = pypdf.PdfReader(fpath)
    splits = []
    split = ""
    for i, page in enumerate(pdfReader.pages):
        split += page.extract_text()
        if len(split) > chunk_chars:
            splits.append(split[:chunk_chars])
            split = split[chunk_chars - overlap:]
    if split:
        splits.append(split)
    return splits

def create_ix(splits, modelo, prompt, claveapi, user_query):
    # Crear un índice de base de datos vectorial de PDF con una nueva cadena de control de calidad e historial de chat
    embeddings = OpenAIEmbeddings(openai_api_key=claveapi)
    db = Chroma.from_texts(splits, embeddings)
    retriever = db.as_retriever()
    # Inicializar el modelo RetrievalQA
    qa = RetrievalQA(model=modelo, retriever=retriever)

    return qa

def preguntar_a_pdf(query, selected_pdf, claveapi, modelo):
    if claveapi:
        # Split text and create index
        d = split_pdf(selected_pdf, chunk_chars=1000)

        # Query
        user_query = query
        print(f"Esta es la query: {query}")
        qa = create_ix(d, modelo, prompt, claveapi, user_query)
        try:
            # Get response
            result = qa.run(query)
            print(result)
            output = result["answer"]

            # Prepare response data
            response_data = {
                'query': query,
                'output': output
            }

            print(response_data)
            # Convertir el diccionario en una cadena JSON
            json_data = json.dumps({'chat_history': [response_data]})
            # Devolver la cadena JSON como respuesta
            print(json_data)

        except openai.error.InvalidRequestError as e:
            print(f"La excepción es: {e}")

    else:
        print("Please enter OpenAI Key and select a PDF file")

query = input("Indica tu pregunta: ")

preguntar_a_pdf(query, path, claveapi, modelo)
