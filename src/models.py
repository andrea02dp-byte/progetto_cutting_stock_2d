class Piece:
    """
    Rappresenta un pezzo rettangolare richiesto (item).
    """
    def __init__(self, id, width, height, demand): # Cambiato da piece_id a id
        self.id = id
        # Normalizzazione: la dimensione maggiore è sempre width (W >= H)
        self.w = max(width, height)
        self.h = min(width, height)
        self.demand = demand

    def __repr__(self):
        return f"Pezzo_{self.id}({self.w}x{self.h}, qta={self.demand})"


class Plate:
    """
    Rappresenta una lastra grezza disponibile in magazzino (bin).
    """
    def __init__(self, id, width, height, quantity): # Cambiato da plate_id a id
        self.id = id
        # Normalizzazione: la dimensione maggiore è sempre width (W >= H)
        self.w = max(width, height)
        self.h = min(width, height)
        self.quantity = quantity

    def __repr__(self):
        return f"Lastra_{self.id}({self.w}x{self.h}, disp={self.quantity})"

"""
Mentre le classi Piece e Plate definiscono i vincoli del problema (domanda e disponibilità),
la classe Pattern modella la variabile decisionale del problema. 
Essa rappresenta una configurazione di taglio geometricamente valida e associa un set di pezzi 
a una specifica tipologia di lastra, permettendo al Master Problem di valutare l'efficienza 
complessiva della soluzione. il Pattern è la variabile e il suo valore nella soluzione è il 
numero di lastre che seguono quello schema
"""
class Pattern:
    """
    Rappresenta una configurazione di taglio (colonna del Master LP).
    """
    def __init__(self, plate_id, pieces_dict):
        self.plate_id = plate_id
        self.pieces = pieces_dict 

    def get_count(self, piece_index):
        return self.pieces.get(piece_index, 0)

    def __repr__(self):
        return f"Pattern(Lastra:{self.plate_id}, Pezzi:{self.pieces})"