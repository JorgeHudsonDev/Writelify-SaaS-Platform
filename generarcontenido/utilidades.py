# Legacy (2023). Nuevo en 2026: imports de LangChain 0.3, SerpAPI y ecommercetools opcionales, sin imprimir claves y errores que se lanzan en vez de devolver respuestas HTTP.
# El código sin marcar es el original; los bloques entre [NUEVO 2026] y [FIN NUEVO 2026] se añadieron o cambiaron en 2026.
# [NUEVO 2026]
import os
import openai
import pypdf
import concurrent.futures
import requests
import json
import logging
from trafilatura import fetch_url, extract
# [NUEVO 2026]
try:
    from serpapi import GoogleSearch  # Opcional: la función de SERP está desactivada
except ImportError:
    GoogleSearch = None
try:
    from ecommercetools import seo  # Opcional: ya no se instala en Python moderno
except ImportError:
    seo = None
# [FIN NUEVO 2026]
from bs4 import BeautifulSoup
# [NUEVO 2026]
from langchain_community.vectorstores import FAISS
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain.chains import ConversationalRetrievalChain
# [FIN NUEVO 2026]
from django.http import JsonResponse, HttpResponse
from app.models import Account
# [NUEVO 2026]
from langchain_core.prompts.chat import (
    ChatPromptTemplate,
    SystemMessagePromptTemplate,
    HumanMessagePromptTemplate,
)

# Scraping
def scraping_urls_trafilatura(urls):
    contenidos = []

    for url in urls:
        try:
            req = fetch_url(url)
            content = extract(req, include_tables=None, include_comments=None, include_images=None, include_links=None)
            contenidos.append(content)
        
        except Exception as e:
            print(f"Error al obtener contenido de la URL {url}: {str(e)}")

    return contenidos

def scraping_urls_bs4(urls):
    contenidos = []
    
    for url in urls:
        try:
            req = requests.get(url, verify=False)
            soup = BeautifulSoup(req.content, 'html.parser')
            content = soup.get_text()
            contenidos.append(content)
        except Exception as e:
            print(f"Error al obtener contenido de la URL {url}: {str(e)}")

    return contenidos

def scraping_urls(urls):
    logging.info("Proceso de scraping iniciado")
    contenidos = []

    with concurrent.futures.ThreadPoolExecutor() as executor:
        futures = []
        for url in urls:
            future = executor.submit(scraping_url, url)
            futures.append(future)

        for future in concurrent.futures.as_completed(futures):
            try:
                result = future.result()
                if result:
                    contenidos.extend(result)
                    logging.info(f"URL scrapeada exitosamente: {future.result()}")
            except Exception as e:
                logging.error(f"Error al obtener contenido de la URL: {str(e)}")

    return contenidos

def scraping_url(url):
    try:
        return scraping_urls_trafilatura([url])
    except Exception:
        try:
            return scraping_urls_bs4([url])
        except Exception as e:
            logging.error(f"Error al obtener contenido de la URL {url}: {str(e)}")
            return None

# Obtener resultados de Google SERP
def googleserp_ecommtools(keyword, serp):
    # [NUEVO 2026]
    if seo is None:
        return None
    # [FIN NUEVO 2026]
    try:
        results = seo.get_serps(keyword, domain=serp)['link'][:10]
        return results
    except Exception as e:
        print(f"Ocurrió un error: {e}")

def obtenerserp_serpapi(keyword, serp):
    # [NUEVO 2026]
    if GoogleSearch is None or not os.getenv("SERPAPI_API_KEY"):
        return None
    # [FIN NUEVO 2026]
    params = {
        "q": keyword,
        "google_domain": serp,
        # [NUEVO 2026]
        "api_key": os.environ["SERPAPI_API_KEY"]
    }
    search = GoogleSearch(params)
    results = search.get_dict()

    enlaces = []
    for result in results["organic_results"]:
        enlace = result["link"]
        print(enlace+"\n")
        enlaces.append(enlace)

    return enlaces

def obtener_resultados_serp(keyword, serp):
    # [NUEVO 2026]
    resultados1 = resultados2 = None
    with concurrent.futures.ThreadPoolExecutor() as executor:
        try:
            # Lanzar las dos funciones en paralelo
            future1 = executor.submit(googleserp_ecommtools, keyword, serp)
            future2 = executor.submit(obtenerserp_serpapi, keyword, serp)

            # Obtener los resultados de las dos funciones
            resultados1 = future1.result()
            resultados2 = future2.result()
        except Exception as e:
            print(f"Ocurrió un error en una de las funciones: {str(e)}")

    # Combinar los resultados de las funciones que no fallaron
    resultados = []
    if resultados1 is not None:
        resultados.extend(resultados1)
    if resultados2 is not None:
        resultados.extend(resultados2)
    return resultados

#  QA template and general prompt 
system_template="""Utilice las siguientes piezas de contexto para responder a la pregunta de los usuarios.
Si no sabe la respuesta, simplemente diga que no sabe, no intente inventar una respuesta.
----------------
{context}"""
messages = [
    SystemMessagePromptTemplate.from_template(system_template),
    HumanMessagePromptTemplate.from_template("{question}")
]
prompt = ChatPromptTemplate.from_messages(messages)

# Procesado de documentos
def split_pdf(fpath, chunk_chars=2000, overlap=50):
    # Preprocesar el PDF en fragmentos
    pdfReader = pypdf.PdfReader(fpath)
    splits = []
    split = ""
    # [NUEVO 2026]
    for page in pdfReader.pages:
        split += page.extract_text() or ""
        while len(split) > chunk_chars:
    # [FIN NUEVO 2026]
            splits.append(split[:chunk_chars])
            split = split[chunk_chars - overlap:]
    # [NUEVO 2026]
    if split.strip():
        splits.append(split)
    if not splits:
        raise Exception('El PDF no tiene texto que se pueda leer (¿es un escaneo?).')
    # [FIN NUEVO 2026]
    return splits

def split_texts(texts, chunk_chars=2000, overlap=50):
    splits = []
    
    for text in texts:
        if text is not None and text != "":
            text_length = len(text)
            if text_length <= chunk_chars:
                splits.append(text)
            else:
                start = 0
                while start < text_length:
                    end = min(start + chunk_chars, text_length)
                    splits.append(text[start:end])
                    start += chunk_chars - overlap
    return splits

def create_ix(splits, modelo, _general_prompt, api_key):
    # Crear un índice de base de datos vectorial de PDF con una nueva cadena de control de calidad e historial de chat
    embeddings = OpenAIEmbeddings(openai_api_key=api_key)
    ix = FAISS.from_texts(splits, embeddings)
    # Usar ChatGPT con la cadena de control de calidad del índice
    llm = ChatOpenAI(temperature=0.7, max_tokens=2000, openai_api_key=api_key, model_name=modelo)
    # [NUEVO 2026]
    qa = ConversationalRetrievalChain.from_llm(llm, ix.as_retriever(), combine_docs_chain_kwargs={'prompt': _general_prompt})
    chat_history = []
    return qa, chat_history

def preguntar_a_pdf(query, selected_pdf, claveapi, modelo):    
    if claveapi:
        past_queries = []
        generated_outputs = []

        print(f"Este es el modelo: {modelo}")

        # Split text and create index
        d = split_pdf(selected_pdf, chunk_chars=1000)

        #Query
        query = query
        qa, chat_history = create_ix(d, modelo, prompt, api_key=claveapi)
        print("Llego hasta crear el índice")

        try:
            # Get response
            # [NUEVO 2026]
            result = qa.invoke({"question": query, "chat_history": chat_history})
            output = result["answer"]
            # Update history
            chat_history.append((query, output))
            past_queries.append(query)
            generated_outputs.append(output)

            # Prepare response data
            response_data = []
            for i in range(len(generated_outputs) - 1, -1, -1):
                response_data.append({
                    'query': past_queries[i],
                    'output': generated_outputs[i]
                })

            # Return response data as a dictionary
            return {'chat_history': response_data}
    
        # [NUEVO 2026]
        except openai.BadRequestError as e:
            raise Exception(f'OpenAI rechazó la petición: {getattr(e, "message", e)}') from e
        # [FIN NUEVO 2026]
    else:
        print("Please enter OpenAI Key and select a PDF file")

def preguntar_a_base_conocimiento(query, contenidos, claveapi, modelo):    
    if claveapi:
        past_queries = []
        generated_outputs = []

        print(f"Este es el modelo: {modelo}")

        # Split text and create index
        d = split_texts(contenidos, chunk_chars=1000)

        #Query
        query = query
        qa, chat_history = create_ix(d, modelo, prompt, api_key=claveapi)
        print("Llego hasta crear el índice")
        
        try:
            # Get response
            # [NUEVO 2026]
            result = qa.invoke({"question": query, "chat_history": chat_history})
            output = result["answer"]
            # Update history
            chat_history.append((query, output))
            past_queries.append(query)
            generated_outputs.append(output)

            # Prepare response data
            response_data = []
            for i in range(len(generated_outputs) - 1, -1, -1):
                response_data.append({
                    'query': past_queries[i],
                    'output': generated_outputs[i]
                })

            # Return response data as a dictionary
            return {'chat_history': response_data}
    
        # [NUEVO 2026]
        except openai.BadRequestError as e:
            raise Exception(f'OpenAI rechazó la petición: {getattr(e, "message", e)}') from e
        # [FIN NUEVO 2026]
    else:
        print("Please enter OpenAI Key and select a PDF file")