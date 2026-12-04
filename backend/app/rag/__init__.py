"""Retrieval-augmented generation for the Knowledge Tutor.

Course PDFs are split into page-aware chunks, embedded with Gemini, stored in MongoDB,
and searched with a hybrid of BM25 keyword ranking and embedding similarity
(fused with Reciprocal Rank Fusion).
"""
