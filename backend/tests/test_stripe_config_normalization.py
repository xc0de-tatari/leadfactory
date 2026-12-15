import unittest
from app.core.config import Settings


class StripeConfigurationTests(unittest.TestCase):
    def test_copied_values_are_trimmed_before_http_and_signature_use(self):
        config = Settings(_env_file=None, stripe_secret_key=" sk_test_synthetic\n",
                          stripe_webhook_secret="whsec_synthetic\r\n",
                          stripe_product_starter=" prod_synthetic ")
        self.assertEqual(config.stripe_secret_key, "sk_test_synthetic")
        self.assertEqual(config.stripe_webhook_secret, "whsec_synthetic")
        self.assertEqual(config.stripe_product_id_for_plan("starter"), "prod_synthetic")

    def test_blank_key_stays_unconfigured(self):
        config = Settings(_env_file=None, stripe_secret_key="\r\n ")
        self.assertEqual(config.stripe_secret_key, "")
