import hashlib

def generate_proof(content):
    return hashlib.sha256(content).hexdigest()

def verify_proof(farmer_id, proof, stored_proofs):
    for fid, stored_proof in stored_proofs:
        if fid == farmer_id and stored_proof == proof:
            return True
    return False
