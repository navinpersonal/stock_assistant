import os
import logging
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

def generate_self_signed_cert(cert_path="data/cert.pem", key_path="data/key.pem"):
    """
    Generates a local, persistent self-signed X.509 SSL certificate and private key 
    using the cryptography library. Adds Subject Alternative Names (SAN) for 
    localhost and 127.0.0.1 to satisfy modern browser security standards.
    """
    if os.path.exists(cert_path) and os.path.exists(key_path):
        logger.info(f"Existing SSL certificate found at {cert_path}")
        return cert_path, key_path

    logger.info("Initializing self-signed SSL certificate generation...")
    try:
        from cryptography import x509
        from cryptography.x509.oid import NameOID
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import rsa
        from cryptography.hazmat.primitives import serialization

        # 1. Generate RSA Private Key (2048 bits)
        private_key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=2048
        )

        # 2. Build X509 Certificate
        subject = issuer = x509.Name([
            x509.NameAttribute(NameOID.COUNTRY_NAME, "IN"),
            x509.NameAttribute(NameOID.STATE_OR_PROVINCE_NAME, "Delhi"),
            x509.NameAttribute(NameOID.LOCALITY_NAME, "New Delhi"),
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Stock Assistant Local Dev"),
            x509.NameAttribute(NameOID.COMMON_NAME, "localhost")
        ])

        cert = x509.CertificateBuilder().subject_name(
            subject
        ).issuer_name(
            issuer
        ).public_key(
            private_key.public_key()
        ).serial_number(
            x509.random_serial_number()
        ).not_valid_before(
            datetime.now() - timedelta(days=1)
        ).not_valid_after(
            datetime.now() + timedelta(days=365 * 5) # Valid for 5 years
        ).add_extension(
            # Crucial: SubjectAlternativeName (SAN) for localhost & local loopback
            x509.SubjectAlternativeName([
                x509.DNSName("localhost"),
                x509.DNSName("127.0.0.1")
            ]),
            critical=False
        ).sign(private_key, hashes.SHA256())

        # 3. Create parent directories if they don't exist
        os.makedirs(os.path.dirname(cert_path), exist_ok=True)
        os.makedirs(os.path.dirname(key_path), exist_ok=True)

        # 4. Serialize and Write Private Key
        with open(key_path, "wb") as f:
            f.write(private_key.private_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PrivateFormat.TraditionalOpenSSL,
                encryption_algorithm=serialization.NoEncryption()
            ))

        # 5. Serialize and Write Certificate
        with open(cert_path, "wb") as f:
            f.write(cert.public_bytes(serialization.Encoding.PEM))

        logger.info(f"Self-signed SSL certificate successfully generated: {cert_path}, {key_path}")
        return cert_path, key_path

    except Exception as e:
        logger.error(f"Error generating self-signed certificate: {str(e)}")
        raise e
