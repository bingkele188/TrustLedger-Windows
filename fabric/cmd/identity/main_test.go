package main

import (
	"crypto/ecdsa"
	"crypto/elliptic"
	"crypto/rand"
	"crypto/x509"
	"crypto/x509/pkix"
	"encoding/hex"
	"encoding/json"
	"encoding/pem"
	secp "github.com/decred/dcrd/dcrec/secp256k1/v4"
	secpecdsa "github.com/decred/dcrd/dcrec/secp256k1/v4/ecdsa"
	"github.com/hyperledger/fabric-chaincode-go/v2/shim"
	msp "github.com/hyperledger/fabric-protos-go-apiv2/msp"
	pb "github.com/hyperledger/fabric-protos-go-apiv2/peer"
	"golang.org/x/crypto/sha3"
	"google.golang.org/protobuf/proto"
	"google.golang.org/protobuf/types/known/timestamppb"
	"math/big"
	"strings"
	"testing"
	"time"
)

type stub struct {
	shim.ChaincodeStubInterface
	state   map[string][]byte
	fn      string
	arg     string
	creator []byte
	tx      string
}

func (s *stub) GetState(k string) ([]byte, error)            { return s.state[k], nil }
func (s *stub) PutState(k string, v []byte) error            { s.state[k] = append([]byte{}, v...); return nil }
func (s *stub) GetFunctionAndParameters() (string, []string) { return s.fn, []string{s.arg} }
func (s *stub) GetCreator() ([]byte, error)                  { return s.creator, nil }
func (s *stub) GetTxID() string                              { return s.tx }
func (s *stub) GetTxTimestamp() (*timestamppb.Timestamp, error) {
	return timestamppb.New(time.Unix(1800000000, 0)), nil
}
func (s *stub) SetEvent(string, []byte) error { return nil }

const owner = "0x1111111111111111111111111111111111111111"

var id = strings.Repeat("a", 64)
var doc = strings.Repeat("b", 64)
var nextDoc = strings.Repeat("c", 64)

func identityFor(t *testing.T, cn, ou string) []byte {
	k, e := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
	if e != nil {
		t.Fatal(e)
	}
	c := &x509.Certificate{SerialNumber: big.NewInt(1), Subject: pkix.Name{CommonName: cn, OrganizationalUnit: []string{ou}}, NotBefore: time.Unix(0, 0), NotAfter: time.Now().Add(time.Hour)}
	der, e := x509.CreateCertificate(rand.Reader, c, c, &k.PublicKey, k)
	if e != nil {
		t.Fatal(e)
	}
	raw, e := proto.Marshal(&msp.SerializedIdentity{Mspid: "Org1MSP", IdBytes: pem.EncodeToMemory(&pem.Block{Type: "CERTIFICATE", Bytes: der})})
	if e != nil {
		t.Fatal(e)
	}
	return raw
}
func invoke(s *stub, f string, v any) *pb.Response {
	s.fn = f
	switch x := v.(type) {
	case string:
		s.arg = x
	default:
		b, _ := json.Marshal(v)
		s.arg = string(b)
	}
	return (&Ledger{}).Invoke(s)
}
func makeStub(t *testing.T) *stub {
	return &stub{state: map[string][]byte{}, creator: identityFor(t, owner, "client"), tx: "tx-1"}
}
func cmd(method, op string, args ...string) Command {
	return Command{Method: method, Args: append([]string{"h:" + strings.Repeat(op, 64), "h:" + id}, args...), Org: 1}
}
func create(s *stub, key string) *pb.Response {
	return invoke(s, "Apply", cmd("create", "1", "h:"+doc, "a:"+key))
}
func assertOK(t *testing.T, r *pb.Response) {
	t.Helper()
	if r.Status != 200 {
		t.Fatal(r.Message)
	}
}
func assertBad(t *testing.T, r *pb.Response) {
	t.Helper()
	if r.Status == 200 {
		t.Fatal("expected rejection")
	}
}
func TestCreateUpdateAndHistory(t *testing.T) {
	s := makeStub(t)
	assertOK(t, create(s, owner))
	assertOK(t, invoke(s, "Apply", cmd("update", "2", "i:1", "h:"+nextDoc)))
	var r Record
	read(s, "id/"+id, &r)
	if r.Revision != 2 || r.Documents["1"] != doc || r.Documents["2"] != nextDoc {
		t.Fatal(r)
	}
}
func TestSameOperationIsIdempotent(t *testing.T) {
	s := makeStub(t)
	a := create(s, owner)
	assertOK(t, a)
	s.tx = "another-tx"
	b := create(s, owner)
	assertOK(t, b)
	if string(a.Payload) != string(b.Payload) {
		t.Fatal("replay changed original receipt")
	}
}
func TestChangedPayloadCannotReuseOperation(t *testing.T) {
	s := makeStub(t)
	assertOK(t, create(s, owner))
	assertBad(t, invoke(s, "Apply", cmd("create", "1", "h:"+nextDoc, "a:"+owner)))
}
func TestDifferentControllerCannotUpdate(t *testing.T) {
	s := makeStub(t)
	assertOK(t, create(s, owner))
	s.creator = identityFor(t, "0x2222222222222222222222222222222222222222", "client")
	assertBad(t, invoke(s, "Apply", cmd("update", "2", "i:1", "h:"+nextDoc)))
}
func TestStaleRevisionRejected(t *testing.T) {
	s := makeStub(t)
	assertOK(t, create(s, owner))
	assertBad(t, invoke(s, "Apply", cmd("update", "2", "i:0", "h:"+nextDoc)))
}
func TestDeactivationPreservesHistoryAndBlocksUpdates(t *testing.T) {
	s := makeStub(t)
	assertOK(t, create(s, owner))
	assertOK(t, invoke(s, "Apply", cmd("deactivate", "3", "i:1")))
	var r Record
	read(s, "id/"+id, &r)
	if r.Active || r.Documents["2"] != doc {
		t.Fatal(r)
	}
	assertBad(t, invoke(s, "Apply", cmd("update", "4", "i:2", "h:"+nextDoc)))
}
func address(k *secp.PrivateKey) string {
	h := sha3.NewLegacyKeccak256()
	h.Write(k.PubKey().SerializeUncompressed()[1:])
	return "0x" + hex.EncodeToString(h.Sum(nil)[12:])
}
func proof(k *secp.PrivateKey, d []byte) string {
	v := secpecdsa.SignCompact(k, d, false)
	return hex.EncodeToString(append(v[1:], v[0]))
}
func TestRotationRequiresBothKeysAndBindsNetwork(t *testing.T) {
	s := makeStub(t)
	k1, _ := secp.GeneratePrivateKey()
	k2, _ := secp.GeneratePrivateKey()
	a1, a2 := address(k1), address(k2)
	cfg := Configuration{strings.Repeat("d", 64), "0x3333333333333333333333333333333333333333"}
	put(s, "configuration", cfg)
	assertOK(t, create(s, a1))
	d, e := rotationDigest(cfg, id, 1, a2, nextDoc, "1800000100")
	if e != nil {
		t.Fatal(e)
	}
	bad := cmd("rotate", "5", "i:1", "a:"+a2, "h:"+nextDoc, "i:1800000100", "b:"+proof(k1, d), "b:"+proof(k1, d))
	assertBad(t, invoke(s, "Apply", bad))
	good := cmd("rotate", "5", "i:1", "a:"+a2, "h:"+nextDoc, "i:1800000100", "b:"+proof(k1, d), "b:"+proof(k2, d))
	assertOK(t, invoke(s, "Apply", good))
	var r Record
	read(s, "id/"+id, &r)
	if r.KeyRevision != 2 || r.Keys["1"] != a1 || r.Keys["2"] != a2 {
		t.Fatal(r)
	}
	other := cfg
	other.Network = strings.Repeat("e", 64)
	different, _ := rotationDigest(other, id, 1, a2, nextDoc, "1800000100")
	if validSignature(different, proof(k1, d), a1) {
		t.Fatal("cross-network proof accepted")
	}
}
func TestOnlyAdminCanConfigureOrImport(t *testing.T) {
	s := makeStub(t)
	assertBad(t, invoke(s, "Configure", Configuration{strings.Repeat("a", 64), owner}))
	assertBad(t, invoke(s, "Import", []Imported{}))
}
func TestNetworkBindingIsImmutable(t *testing.T) {
	s := makeStub(t)
	s.creator = identityFor(t, "Admin@org1.example.com", "admin")
	cfg := Configuration{strings.Repeat("a", 64), owner}
	assertOK(t, invoke(s, "Configure", cfg))
	assertOK(t, invoke(s, "Configure", cfg))
	cfg.Network = strings.Repeat("b", 64)
	assertBad(t, invoke(s, "Configure", cfg))
}
