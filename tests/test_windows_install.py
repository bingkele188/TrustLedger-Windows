"""Installer integrity and preservation checks; no database or blockchain is changed."""
from pathlib import Path
import hashlib, importlib.util, json, tempfile, unittest

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('wsl_installer',ROOT/'scripts/install-wsl.py')
installer=importlib.util.module_from_spec(spec);spec.loader.exec_module(installer)


class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.base=Path(self.temp.name)
        self.source=self.base/'source 中文 with space';self.source.mkdir()
        self.target=self.base/'linux-home/app'
        (self.source/'hello.txt').write_text('hello')
        self.data={'version':'test','platform':'windows-wsl2-linux-amd64','files':[
            {'path':'hello.txt','bytes':5,'sha256':hashlib.sha256(b'hello').hexdigest(),'mode':'0o640'}]}
        self.write_manifest()
    def tearDown(self):self.temp.cleanup()
    def write_manifest(self):(self.source/'DELIVERY-FILES.json').write_text(json.dumps(self.data))
    def test_clean_install_preserves_content_and_modes(self):
        installer.install_files(self.source,self.target)
        self.assertEqual((self.target/'hello.txt').read_text(),'hello')
        self.assertEqual((self.target/'hello.txt').stat().st_mode&0o777,0o640)
    def test_corrupt_source_rejected_before_install(self):
        (self.source/'hello.txt').write_text('wrong')
        with self.assertRaisesRegex(RuntimeError,'损坏'):installer.install_files(self.source,self.target)
        self.assertFalse(self.target.exists())
    def test_same_package_keeps_runtime_and_local_edits(self):
        installer.install_files(self.source,self.target)
        (self.target/'runtime').mkdir();(self.target/'runtime/data').write_text('keep')
        (self.target/'hello.txt').write_text('student edit')
        installer.install_files(self.source,self.target)
        self.assertEqual((self.target/'runtime/data').read_text(),'keep')
        self.assertEqual((self.target/'hello.txt').read_text(),'student edit')
    def test_different_version_cannot_overwrite(self):
        installer.install_files(self.source,self.target)
        self.data['version']='changed';self.write_manifest()
        with self.assertRaisesRegex(RuntimeError,'未覆盖'):installer.install_files(self.source,self.target)
        self.assertEqual((self.target/'hello.txt').read_text(),'hello')
    def test_unrelated_existing_directory_preserved(self):
        self.target.mkdir(parents=True);(self.target/'precious').write_text('keep')
        with self.assertRaisesRegex(RuntimeError,'未覆盖'):installer.install_files(self.source,self.target)
        self.assertEqual((self.target/'precious').read_text(),'keep')
    def test_traversal_rejected(self):
        self.data['files'][0]['path']='../escape';self.write_manifest()
        with self.assertRaisesRegex(RuntimeError,'不安全'):installer.verify_source(self.source)
    def test_source_symlink_rejected(self):
        (self.source/'hello.txt').unlink();(self.base/'outside').write_text('hello')
        (self.source/'hello.txt').symlink_to(self.base/'outside')
        with self.assertRaisesRegex(RuntimeError,'符号链接'):installer.verify_source(self.source)
    def test_runtime_and_wrong_platform_rejected(self):
        self.data['files'][0]['path']='runtime/private';self.write_manifest()
        with self.assertRaisesRegex(RuntimeError,'运行数据'):installer.verify_source(self.source)
        self.data['platform']='darwin-arm64';self.write_manifest()
        with self.assertRaisesRegex(RuntimeError,'Mac'):installer.verify_source(self.source)


if __name__=='__main__':unittest.main()
