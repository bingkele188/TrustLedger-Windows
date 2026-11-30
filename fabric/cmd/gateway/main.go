package main

import (
	"crypto/ecdsa"
	"crypto/elliptic"
	"crypto/rand"
	"crypto/x509"
	"crypto/x509/pkix"
	"encoding/json"
	"encoding/pem"
	"fmt"
	"github.com/hyperledger/fabric-gateway/pkg/client"
	"github.com/hyperledger/fabric-gateway/pkg/identity"
	common "github.com/hyperledger/fabric-protos-go-apiv2/common"
	"google.golang.org/grpc"
	"google.golang.org/grpc/credentials"
	"google.golang.org/protobuf/proto"
	"io"
	"math/big"
	"os"
	"path/filepath"
	"regexp"
	"strings"
	"time"
)

type Config struct {
	Root      string `json:"root"`
	Channel   string `json:"channel"`
	Chaincode string `json:"chaincode"`
	Genesis   string `json:"genesisSha256"`
	Version   string `json:"version"`
	Orderers  int    `json:"orderers"`
}
type Request struct {
	Function string   `json:"function"`
	Args     []string `json:"args"`
	Actor    string   `json:"actor"`
	Submit   bool     `json:"submit"`
}

func first(dir string) ([]byte, error) {
	fs, e := os.ReadDir(dir)
	if e != nil {
		return nil, e
	}
	for _, f := range fs {
		if !f.IsDir() {
			return os.ReadFile(filepath.Join(dir, f.Name()))
		}
	}
	return nil, fmt.Errorf("missing key or certificate")
}
func credentialsFor(c Config, actor string) ([]byte, []byte, error) {
	org := filepath.Join(c.Root, "crypto/peerOrganizations/org1.example.com")
	if actor == "admin" {
		a, e := first(filepath.Join(org, "users/Admin@org1.example.com/msp/signcerts"))
		if e != nil {
			return nil, nil, e
		}
		b, e := first(filepath.Join(org, "users/Admin@org1.example.com/msp/keystore"))
		return a, b, e
	}
	if !regexp.MustCompile(`^0x[0-9a-f]{40}$`).MatchString(actor) {
		return nil, nil, fmt.Errorf("invalid client address")
	}
	dir := filepath.Join(c.Root, "clients", actor)
	certFile, keyFile := filepath.Join(dir, "cert.pem"), filepath.Join(dir, "key.pem")
	if a, e := os.ReadFile(certFile); e == nil {
		b, e := os.ReadFile(keyFile)
		return a, b, e
	}
	if e := os.MkdirAll(dir, 0700); e != nil {
		return nil, nil, e
	}
	// A private directory lock prevents concurrent requests from issuing mismatched key/cert pairs.
	lock := filepath.Join(dir, "issuing")
	until := time.Now().Add(10 * time.Second)
	for {
		e := os.Mkdir(lock, 0700)
		if e == nil {
			break
		}
		if time.Now().After(until) {
			return nil, nil, fmt.Errorf("client issuance busy")
		}
		time.Sleep(30 * time.Millisecond)
	}
	defer os.Remove(lock)
	if a, e := os.ReadFile(certFile); e == nil {
		b, e := os.ReadFile(keyFile)
		return a, b, e
	}
	caPEM, e := os.ReadFile(filepath.Join(org, "ca/ca.org1.example.com-cert.pem"))
	if e != nil {
		return nil, nil, e
	}
	ca, e := identity.CertificateFromPEM(caPEM)
	if e != nil {
		return nil, nil, e
	}
	matches, e := filepath.Glob(filepath.Join(org, "ca/*_sk"))
	if e != nil || len(matches) != 1 {
		return nil, nil, fmt.Errorf("issuer key not found")
	}
	caKeyPEM, e := os.ReadFile(matches[0])
	if e != nil {
		return nil, nil, e
	}
	caKey, e := identity.PrivateKeyFromPEM(caKeyPEM)
	if e != nil {
		return nil, nil, e
	}
	key, e := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
	if e != nil {
		return nil, nil, e
	}
	serial, e := rand.Int(rand.Reader, new(big.Int).Lsh(big.NewInt(1), 128))
	if e != nil {
		return nil, nil, e
	}
	expiry := time.Now().AddDate(2, 0, 0)
	if expiry.After(ca.NotAfter) {
		expiry = ca.NotAfter
	}
	template := &x509.Certificate{SerialNumber: serial, Subject: pkix.Name{CommonName: actor, OrganizationalUnit: []string{"client"}}, NotBefore: time.Now().Add(-time.Minute), NotAfter: expiry, KeyUsage: x509.KeyUsageDigitalSignature, BasicConstraintsValid: true}
	der, e := x509.CreateCertificate(rand.Reader, template, ca, &key.PublicKey, caKey)
	if e != nil {
		return nil, nil, e
	}
	raw, e := x509.MarshalPKCS8PrivateKey(key)
	if e != nil {
		return nil, nil, e
	}
	a := pem.EncodeToMemory(&pem.Block{Type: "CERTIFICATE", Bytes: der})
	b := pem.EncodeToMemory(&pem.Block{Type: "PRIVATE KEY", Bytes: raw})
	if e = os.WriteFile(keyFile, b, 0600); e != nil {
		return nil, nil, e
	}
	if e = os.WriteFile(certFile, a, 0600); e != nil {
		return nil, nil, e
	}
	return a, b, nil
}
func execute() (map[string]any, error) {
	if len(os.Args) != 2 {
		return nil, fmt.Errorf("gateway configuration path required")
	}
	var cfg Config
	b, e := os.ReadFile(os.Args[1])
	if e != nil {
		return nil, e
	}
	if e = json.Unmarshal(b, &cfg); e != nil {
		return nil, e
	}
	var req Request
	if e = json.NewDecoder(io.LimitReader(os.Stdin, 2<<20)).Decode(&req); e != nil {
		return nil, e
	}
	cp, kp, e := credentialsFor(cfg, req.Actor)
	if e != nil {
		return nil, e
	}
	cert, e := identity.CertificateFromPEM(cp)
	if e != nil {
		return nil, e
	}
	id, e := identity.NewX509Identity("Org1MSP", cert)
	if e != nil {
		return nil, e
	}
	key, e := identity.PrivateKeyFromPEM(kp)
	if e != nil {
		return nil, e
	}
	sign, e := identity.NewPrivateKeySign(key)
	if e != nil {
		return nil, e
	}
	ca, e := os.ReadFile(filepath.Join(cfg.Root, "crypto/peerOrganizations/org1.example.com/peers/peer0.org1.example.com/tls/ca.crt"))
	if e != nil {
		return nil, e
	}
	pool := x509.NewCertPool()
	if !pool.AppendCertsFromPEM(ca) {
		return nil, fmt.Errorf("invalid peer TLS root")
	}
	conn, e := grpc.NewClient("127.0.0.1:27151", grpc.WithTransportCredentials(credentials.NewClientTLSFromCert(pool, "peer0.org1.example.com")))
	if e != nil {
		return nil, e
	}
	defer conn.Close()
	gw, e := client.Connect(id, client.WithSign(sign), client.WithClientConnection(conn), client.WithEvaluateTimeout(4*time.Second), client.WithEndorseTimeout(8*time.Second), client.WithSubmitTimeout(4*time.Second), client.WithCommitStatusTimeout(12*time.Second))
	if e != nil {
		return nil, e
	}
	defer gw.Close()
	network := gw.GetNetwork(cfg.Channel)
	if req.Function == "__status" {
		raw, e := network.GetContract("qscc").EvaluateTransaction("GetChainInfo", cfg.Channel)
		if e != nil {
			return nil, e
		}
		var info common.BlockchainInfo
		if e = proto.Unmarshal(raw, &info); e != nil {
			return nil, e
		}
		return map[string]any{"height": info.Height, "channel": cfg.Channel, "chaincode": cfg.Chaincode, "genesis": cfg.Genesis, "configuredOrderers": cfg.Orderers, "version": cfg.Version, "connected": true}, nil
	}
	contract := network.GetContract(cfg.Chaincode)
	if req.Submit {
		value, commit, e := contract.SubmitAsync(req.Function, client.WithArguments(req.Args...))
		if e != nil {
			return nil, e
		}
		status, e := commit.Status()
		if e != nil {
			return nil, e
		}
		if !status.Successful {
			return nil, fmt.Errorf("transaction invalid: %s", status.Code.String())
		}
		return map[string]any{"result": json.RawMessage(value), "transactionId": status.TransactionID, "blockNumber": status.BlockNumber, "valid": true}, nil
	}
	value, e := contract.EvaluateTransaction(req.Function, req.Args...)
	if e != nil {
		return nil, e
	}
	return map[string]any{"result": json.RawMessage(value)}, nil
}
func main() {
	r, e := execute()
	if e != nil {
		m := e.Error()
		json.NewEncoder(os.Stdout).Encode(map[string]any{"error": m, "rejected": strings.Contains(m, "chaincode response 500") || strings.Contains(m, "transaction invalid:")})
		os.Exit(2)
	}
	json.NewEncoder(os.Stdout).Encode(r)
}
