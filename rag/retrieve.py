# rag/retrieve.py
"""
Módulo de recuperación de RAG mínimo.
Implementa un recuperador TF-IDF en Python puro para buscar los trozos de
documento más relevantes dada una consulta del usuario.
"""

import os
import re
import math
import json
import logging

LOGGER = logging.getLogger("rag_retriever")

class TFIDFRetriever:
    def __init__(self, docs_dir: str = None, index_path: str = None):
        # Rutas por defecto relativas al directorio raíz del proyecto
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.docs_dir = docs_dir or os.path.join(base_dir, "docs")
        self.index_path = index_path or os.path.join(base_dir, "rag", "index.json")
        
        self.chunks = []
        self.vocab = set()
        self.idf = {}
        self.tfidf_matrix = []
        
        self.load_index()

    def _tokenize(self, text: str) -> list[str]:
        """Normaliza y divide el texto en palabras."""
        text = text.lower()
        # Elimina acentos básicos para mejor coincidencia
        replacements = [("á", "a"), ("é", "e"), ("í", "i"), ("ó", "o"), ("ú", "u")]
        for term, replacement in replacements:
            text = text.replace(term, replacement)
        words = re.findall(r'[a-z0-9ñü]+', text)
        return words

    def load_index(self):
        """Intenta cargar el índice serializado; si no existe, lo construye al vuelo."""
        if os.path.exists(self.index_path):
            try:
                with open(self.index_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                self.chunks = data["chunks"]
                self.vocab = set(data["vocab"])
                self.idf = data["idf"]
                self.tfidf_matrix = data["tfidf_matrix"]
                LOGGER.info("Índice de RAG cargado correctamente desde %s", self.index_path)
                return
            except Exception as e:
                LOGGER.warning("Error al cargar index.json (%s). Construyendo al vuelo...", e)

        # Construcción dinámica al vuelo
        self.build_index()

    def build_index(self):
        """Crea el índice a partir de los archivos en docs_dir."""
        if not os.path.exists(self.docs_dir):
            LOGGER.warning("Directorio de documentos %s no encontrado.", self.docs_dir)
            return

        raw_chunks = []
        # 1. Leer y segmentar documentos (Sentence-based chunking)
        for filename in os.listdir(self.docs_dir):
            if filename.endswith(".txt"):
                path = os.path.join(self.docs_dir, filename)
                with open(path, "r", encoding="utf-8") as f:
                    content = f.read().strip()
                
                # Dividir por oraciones para hacer trozos pequeños pero coherentes (chunking)
                sentences = re.split(r'(?<=[.!?])\s+', content)
                for s in sentences:
                    if s.strip():
                        raw_chunks.append({
                            "doc": filename,
                            "text": s.strip()
                        })

        self.chunks = raw_chunks
        
        # 2. Calcular Frecuencia de Término (TF)
        doc_tfs = []
        for chunk in self.chunks:
            tokens = self._tokenize(chunk["text"])
            tf = {}
            for t in tokens:
                tf[t] = tf.get(t, 0.0) + 1.0
            doc_tfs.append(tf)
            self.vocab.update(tokens)

        # 3. Calcular Frecuencia Inversa de Documento (IDF)
        num_docs = len(self.chunks)
        for term in self.vocab:
            docs_with_term = sum(1 for tf in doc_tfs if term in tf)
            # Suavizado de IDF para evitar división por cero
            self.idf[term] = math.log((1 + num_docs) / (1 + docs_with_term)) + 1.0

        # 4. Calcular matriz de Vectores TF-IDF con normalización L2
        for tf in doc_tfs:
            vector = {}
            norm = 0.0
            for term, count in tf.items():
                val = count * self.idf.get(term, 0.0)
                vector[term] = val
                norm += val * val
            
            norm = math.sqrt(norm)
            if norm > 0:
                for term in vector:
                    vector[term] /= norm
            self.tfidf_matrix.append(vector)
            
        LOGGER.info("Índice de RAG construido al vuelo. %d trozos indexados.", len(self.chunks))

    def retrieve(self, query: str, k: int = 1) -> list[dict]:
        """Devuelve los top-k trozos de documentos más similares a la consulta."""
        query_tokens = self._tokenize(query)
        if not query_tokens or not self.tfidf_matrix:
            return []

        # Vector TF-IDF de la consulta
        query_tf = {}
        for t in query_tokens:
            query_tf[t] = query_tf.get(t, 0.0) + 1.0
        
        query_vector = {}
        q_norm = 0.0
        for term, count in query_tf.items():
            if term in self.vocab:
                val = count * self.idf.get(term, 0.0)
                query_vector[term] = val
                q_norm += val * val
        
        q_norm = math.sqrt(q_norm)
        if q_norm > 0:
            for term in query_vector:
                query_vector[term] /= q_norm

        # Calcular similitud coseno con cada trozo
        scores = []
        for i, doc_vector in enumerate(self.tfidf_matrix):
            sim = 0.0
            for term, val in query_vector.items():
                if term in doc_vector:
                    sim += val * doc_vector[term]
            scores.append((sim, self.chunks[i]))

        # Ordenar por puntuación descendente
        scores.sort(key=lambda x: x[0], reverse=True)
        
        # Devolver sólo los que tengan una similitud mayor que 0
        results = [item for sim, item in scores if sim > 0.0]
        return results[:k]


# Instancia única reutilizable
_retriever = None

def retrieve_chunks(query: str, k: int = 1) -> list[dict]:
    """Función de conveniencia pública para recuperar trozos relevantes."""
    global _retriever
    if _retriever is None:
        _retriever = TFIDFRetriever()
    return _retriever.retrieve(query, k=k)
