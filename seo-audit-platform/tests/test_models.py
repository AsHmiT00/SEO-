from app.nlp.model_manager import ModelManager

manager = ModelManager()

print()

print(manager.get_spacy())

print()

print(manager.get_keybert())

print()

print(manager.get_embedding_model())