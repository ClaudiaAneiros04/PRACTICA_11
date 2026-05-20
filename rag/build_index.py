# rag/build_index.py
"""
Script para compilar y guardar el índice de RAG de forma persistente.
Genera el archivo 'rag/index.json' a partir de los documentos de 'docs/'.
"""

import os
import json
import sys

# Asegurar que el directorio raíz está en el PATH
base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, base_dir)

from rag.retrieve import TFIDFRetriever

def build_and_save():
    docs_dir = os.path.join(base_dir, "docs")
    index_path = os.path.join(base_dir, "rag", "index.json")
    
    print(f"Cargando y troceando documentos desde: {docs_dir}")
    
    # Crear e inicializar el indexador
    retriever = TFIDFRetriever(docs_dir=docs_dir, index_path=index_path)
    retriever.build_index()
    
    # Serializar el estado del índice
    index_data = {
        "chunks": retriever.chunks,
        "vocab": list(retriever.vocab),
        "idf": retriever.idf,
        "tfidf_matrix": retriever.tfidf_matrix
    }
    
    # Guardar en index.json
    os.makedirs(os.path.dirname(index_path), exist_ok=True)
    with open(index_path, "w", encoding="utf-8") as f:
        json.dump(index_data, f, ensure_ascii=False, indent=2)
        
    print(f"¡Índice RAG guardado correctamente con {len(retriever.chunks)} trozos!")
    print(f"Archivo de índice creado en: {index_path}")

if __name__ == "__main__":
    build_and_save()
