import base64
import hashlib
from io import BytesIO
from pathlib import Path
import unittest
from unittest.mock import patch
import joblib
import sklearn
from streamlit.testing.v1 import AppTest
from demo_publica import cargar_demo
from cloud_model import cargar_cloud

class CloudTests(unittest.TestCase):
    def app(self):
        import copy
        bundle=copy.deepcopy(cargar_demo())
        bundle['metadata'].update(deployment='cloud-sanitized-v1',sklearn=sklearn.__version__,synthetic=False)
        buf=BytesIO();joblib.dump(bundle,buf);raw=buf.getvalue()
        a=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'cloud/streamlit_app.py'),default_timeout=30)
        a.secrets['quotescore_model_b64']=base64.b64encode(raw).decode()
        a.secrets['quotescore_model_sha256']=hashlib.sha256(raw).hexdigest()
        return a

    def test_real_mode_session_isolated_and_upload_requires_consent(self):
        cargar_cloud.clear()
        with patch('modelo.cargar_modelo',side_effect=AssertionError('Local model access')),patch('modelo.carpeta_privada',side_effect=AssertionError('Local store access')):
            a=self.app().run()
            self.assertFalse(a.exception)
            self.assertTrue(a.get('file_uploader')[0].proto.disabled)
            a.checkbox(key='pdf_consent').check().run()
            self.assertFalse(a.get('file_uploader')[0].proto.disabled)
            a.text_input(key='f_destino').set_value('Aruba')
            a.checkbox(key='f_confirmed').check()
            next(b for b in a.button if b.label=='Evaluar y guardar').click().run()
            self.assertFalse(a.exception)
            self.assertFalse(a.error)
            self.assertEqual(len(a.session_state['demo_records']),1)
            b=self.app().run()
            self.assertNotIn('demo_records',b.session_state)
        cargar_cloud.clear()

    def test_bad_hash_stops_without_loading_artifact(self):
        cargar_cloud.clear()
        a=self.app();a.secrets['quotescore_model_sha256']='wrong'
        with patch('cloud_model.joblib.load',side_effect=AssertionError('Must not deserialize')):
            a.run()
        self.assertFalse(a.exception)
        self.assertTrue(a.error)
        cargar_cloud.clear()

    def test_cloud_example_uses_pdf_parser_and_preserves_upload_consent(self):
        cargar_cloud.clear()
        a = self.app().run()
        next(button for button in a.button
             if button.label == 'Probar con una cotización ficticia').click().run()
        self.assertFalse(a.exception)
        self.assertEqual(a.text_input(key='f_destino').value, 'Río de Janeiro')
        self.assertEqual(a.number_input(key='f_pax').value, 3)
        self.assertTrue(a.get('file_uploader')[0].proto.disabled)
        self.assertFalse(a.checkbox(key='f_confirmed').value)
        a.checkbox(key='f_confirmed').check()
        next(button for button in a.button if button.label == 'Evaluar y guardar').click().run()
        self.assertFalse(a.exception)
        self.assertFalse(a.error)
        records = a.session_state['demo_records']
        record = next(iter(records.values()))
        self.assertTrue(record['input']['es_ejemplo'])
        self.assertTrue(any('de concretar la venta' in item.value for item in a.markdown))
        self.assertTrue(any('cotizaciones de referencia' in item.value for item in a.markdown))
        next(button for button in a.button if button.label == 'Nueva cotización').click().run()
        self.assertFalse(a.exception)
        self.assertFalse('example_loaded' in a.session_state and a.session_state['example_loaded'])
        a.text_input(key='f_destino').set_value('Aruba')
        a.checkbox(key='f_confirmed').check()
        next(button for button in a.button if button.label == 'Evaluar y guardar').click().run()
        self.assertFalse(a.exception)
        self.assertFalse(a.error)
        self.assertEqual(len(a.session_state['demo_records']), 2)
        self.assertFalse(list(a.session_state['demo_records'].values())[-1]['input']['es_ejemplo'])
        cargar_cloud.clear()

    def test_cleared_quote_date_shows_validation_message(self):
        cargar_cloud.clear()
        a = self.app().run()
        a.text_input(key='f_destino').set_value('Aruba')
        a.date_input(key='f_fecha_cotizacion').set_value(None)
        a.checkbox(key='f_confirmed').check()
        next(button for button in a.button if button.label == 'Evaluar').click().run()
        self.assertFalse(a.exception)
        self.assertTrue(any('fecha real de envío' in error.value for error in a.error))
        cargar_cloud.clear()

    def test_sales_potential_reverses_loss_risk_and_keeps_colors(self):
        for risk, potential, color in (('Bajo', 'alto', '#16845a'),
                                       ('Medio', 'medio', '#ad7100'),
                                       ('Alto', 'bajo', '#cd4343')):
            with self.subTest(risk=risk):
                cargar_cloud.clear()
                prediction = dict(level=risk, below=12, total=32, percentile=37.5,
                                  reference_cutoff='2026-11-08', warnings=[],
                                  model_version='fixture')
                with patch('modelo.evaluar', return_value=prediction):
                    a = self.app().run()
                    a.text_input(key='f_destino').set_value('Aruba')
                    a.checkbox(key='f_confirmed').check()
                    next(button for button in a.button if button.label == 'Evaluar').click().run()
                self.assertFalse(a.exception)
                cards = [item.value for item in a.markdown
                         if f'Potencial {potential} de concretar la venta' in item.value]
                self.assertEqual(len(cards), 1)
                self.assertIn(color, cards[0])
        cargar_cloud.clear()
