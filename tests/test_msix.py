"""The Microsoft Store manifest (packaging/msix.py)."""
import importlib.util
import os
import xml.dom.minidom

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("vexor_msix", os.path.join(ROOT, "packaging", "msix.py"))
msix = importlib.util.module_from_spec(spec)
spec.loader.exec_module(msix)


def identity(env):
    return xml.dom.minidom.parseString(msix.manifest("1.0.7.0", env)).getElementsByTagName("Identity")[0]


def test_uses_the_partner_center_identity_and_escapes_it():
    i = identity({"STORE_NAME": "123.VEXOR", "STORE_PUBLISHER": 'CN="A & B"'})
    assert (i.getAttribute("Name"), i.getAttribute("Publisher")) == ("123.VEXOR", 'CN="A & B"')
    assert i.getAttribute("Version") == "1.0.7.0"


def test_empty_repository_variables_fall_back_to_the_test_identity():
    assert identity({"STORE_NAME": "", "STORE_PUBLISHER": ""}).getAttribute("Publisher") == "CN=VEXOR-TEST"


@pytest.mark.parametrize("bad", ["0.0.1.0", "1.0.1", "1.0.0.5", "1.0.x.0"])
def test_refuses_versions_the_store_rejects(bad):
    with pytest.raises(ValueError):
        msix.manifest(bad, {})
