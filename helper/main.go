// UniFi gateway HTTPS and local load test. Standard library only.
package main

import (
	"crypto/tls"
	"encoding/base64"
	"encoding/binary"
	"fmt"
	"io"
	"log"
	"net"
	"net/http"
	"net/http/httputil"
	"net/netip"
	"net/url"
	"os"
	"sort"
	"strconv"
	"strings"
	"sync/atomic"
	"time"
)

// Each socket is bound to one LAN device and the same exact gateway IPv4.
// Refuse unlisted peers before the TLS handshake.
type limited struct {
	net.Listener
	sources []netip.Prefix
}

func (l limited) Accept() (net.Conn, error) {
	for {
		c, e := l.Listener.Accept()
		if e != nil {
			return nil, e
		}
		if a, ok := c.RemoteAddr().(*net.TCPAddr); ok {
			for _, src := range l.sources {
				if src.Contains(a.AddrPort().Addr().Unmap()) {
					return c, nil
				}
			}
		}
		c.Close()
	}
}
func parseSources(group string) ([]netip.Prefix, error) {
	var sources []netip.Prefix
	for _, entry := range strings.Split(group, ",") {
		src, err := netip.ParsePrefix(entry)
		if err != nil || !src.Addr().Is4() || !src.Addr().IsPrivate() || src.Bits() < 16 || src != src.Masked() || len(sources) >= 64 {
			return nil, fmt.Errorf("invalid panel source")
		}
		sources = append(sources, src)
	}
	return sources, nil
}

func panel(address, allowed, cert, key string) {
	groups := strings.Split(allowed, ";")
	if len(groups) > 16 || os.Getenv("LISTEN_FDS") != strconv.Itoa(len(groups)) || os.Getenv("LISTEN_PID") != strconv.Itoa(os.Getpid()) {
		log.Fatal("systemd socket required")
	}
	var listeners []limited
	for i, group := range groups {
		sources, err := parseSources(group)
		if group == "-" && i == 0 && len(groups) > 1 {
			sources = nil
		} else if err != nil {
			log.Fatal(err)
		}
		file := os.NewFile(uintptr(3+i), "lan")
		listener, err := net.FileListener(file)
		file.Close()
		if err != nil {
			log.Fatal(err)
		}
		if listener.Addr().String() != address {
			log.Fatal("unexpected listener")
		}
		listeners = append(listeners, limited{listener, sources})
	}
	port := os.Getenv("UCG_WEB_PORT")
	if port == "" {
		port = "13000"
	}
	num, err := strconv.Atoi(port)
	if err != nil || num < 1024 || num > 65535 {
		log.Fatal("invalid local HTTP port")
	}
	upstream, _ := url.Parse("http://127.0.0.1:" + strconv.Itoa(num))
	proxy := &httputil.ReverseProxy{Rewrite: func(p *httputil.ProxyRequest) {
		p.SetURL(upstream)
		p.Out.Host = p.In.Host
		// Browser cookies for the UniFi console share this IP across ports.
		// Only the AdGuard session is relevant to this upstream.
		p.Out.Header.Del("Cookie")
		if session, err := p.In.Cookie("agh_session"); err == nil {
			p.Out.AddCookie(session)
		}
		p.Out.Header.Del("X-Real-IP")
		p.SetXForwarded()
	}, Transport: &http.Transport{ResponseHeaderTimeout: 75 * time.Second}, ModifyResponse: func(r *http.Response) error {
		cookies := r.Cookies()
		r.Header.Del("Set-Cookie")
		if len(cookies) > 0 {
			for _, c := range cookies {
				if c.Name != "agh_session" {
					continue
				}
				c.Domain = ""
				c.Secure = true
				c.HttpOnly = true
				c.SameSite = http.SameSiteStrictMode
				r.Header.Add("Set-Cookie", c.String())
			}
		}
		return nil
	}}
	handler := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Host != address || (r.Header.Get("Origin") != "" && r.Header.Get("Origin") != "https://"+address) || r.Method == "CONNECT" {
			http.Error(w, "Forbidden", 403)
			return
		}
		w.Header().Set("X-Frame-Options", "DENY")
		w.Header().Set("X-Content-Type-Options", "nosniff")
		w.Header().Set("Referrer-Policy", "same-origin")
		proxy.ServeHTTP(w, r)
	})
	srv := http.Server{Handler: handler, ReadHeaderTimeout: 6 * time.Second, ReadTimeout: 45 * time.Second, WriteTimeout: 90 * time.Second, IdleTimeout: 60 * time.Second, MaxHeaderBytes: 32768, TLSConfig: &tls.Config{MinVersion: tls.VersionTLS12}}
	errors := make(chan error, len(listeners))
	for _, l := range listeners {
		go func(listener limited) { errors <- srv.ServeTLS(listener, cert, key) }(l)
	}
	log.Fatal(<-errors)
}
func value(path, label string) int64 {
	data, _ := os.ReadFile(path)
	for _, line := range strings.Split(string(data), "\n") {
		f := strings.Fields(line)
		if len(f) > 1 && f[0] == label {
			n, _ := strconv.ParseInt(f[1], 10, 64)
			return n
		}
	}
	return 0
}
func ticks(pid string) int64 {
	b, _ := os.ReadFile("/proc/" + pid + "/stat")
	f := strings.Fields(string(b))
	if len(f) < 15 {
		log.Fatal("AdGuard stopped")
	}
	u, _ := strconv.ParseInt(f[13], 10, 64)
	s, _ := strconv.ParseInt(f[14], 10, 64)
	return u + s
}
func query(c net.Conn, id int, name string, want uint32) bool {
	b := make([]byte, 12, 512)
	binary.BigEndian.PutUint16(b, uint16(id))
	b[2] = 1
	b[5] = 1
	for _, s := range strings.Split(name, ".") {
		b = append(b, byte(len(s)))
		b = append(b, []byte(s)...)
	}
	b = append(b, 0, 0, 1, 0, 1)
	c.SetDeadline(time.Now().Add(300 * time.Millisecond))
	if _, e := c.Write(b); e != nil {
		return false
	}
	ans := make([]byte, 1500)
	n, e := c.Read(ans)
	ok := e == nil && n >= len(b)+16 && binary.BigEndian.Uint16(ans) == uint16(id) && ans[2]&128 != 0 && ans[3]&15 == 0 && binary.BigEndian.Uint16(ans[6:]) == 1 && binary.BigEndian.Uint32(ans[n-4:n]) == want
	if !ok {
		fmt.Printf("invalid synthetic reply n=%d err=%v dns=%x\n", n, e, ans[:n])
	}
	return ok
}

// A local DNS-over-HTTPS origin. It only returns a synthetic TEST-NET
// address. Keeping this in the private namespace exercises the real
// forwarding path, TLS and cache without requesting third-party domains.
func origin(cert, key string) *atomic.Uint64 {
	counter := new(atomic.Uint64)
	listener, err := net.Listen("tcp4", "127.0.0.1:5533")
	if err != nil {
		log.Fatal(err)
	}
	mux := http.NewServeMux()
	mux.HandleFunc("/dns-query", func(w http.ResponseWriter, r *http.Request) {
		data, err := io.ReadAll(io.LimitReader(r.Body, 4096))
		if r.Method == "GET" {
			data, err = base64.RawURLEncoding.DecodeString(r.URL.Query().Get("dns"))
		}
		if err != nil || len(data) < 17 || (r.Method != "POST" && r.Method != "GET") {
			http.Error(w, "bad request", 400)
			return
		}
		offset := 12
		for offset < len(data) && data[offset] != 0 {
			offset += 1 + int(data[offset])
		}
		if offset+5 > len(data) {
			http.Error(w, "bad request", 400)
			return
		}
		reply := data[:offset+5]
		binary.BigEndian.PutUint16(reply[2:], 0x8180)
		for i := 6; i < 12; i++ {
			reply[i] = 0
		}
		if binary.BigEndian.Uint16(reply[offset+1:]) == 1 {
			reply[7] = 1
			reply = append(reply, 0xc0, 0x0c, 0, 1, 0, 1, 0, 0, 1, 44, 0, 4, 192, 0, 2, 123)
			counter.Add(1)
		}
		w.Header().Set("Content-Type", "application/dns-message")
		_, _ = w.Write(reply)
	})
	srv := &http.Server{Handler: mux, ReadHeaderTimeout: time.Second * 4}
	go func() { log.Fatal(srv.ServeTLS(listener, cert, key)) }()
	return counter
}
func bench(pid string) {
	// Keep the generator local to AdGuard's private network. No external traffic.
	names, _ := net.Interfaces()
	for _, i := range names {
		if i.Flags&net.FlagUp != 0 && i.Flags&net.FlagLoopback == 0 {
			log.Fatal("non-isolated benchmark refused")
		}
	}
	var clients []net.Conn
	for i := 1; i <= 4; i++ {
		c, err := net.DialUDP("udp4", &net.UDPAddr{IP: net.IPv4(127, 0, byte(i), 1)},
			&net.UDPAddr{IP: net.IPv4(127, 0, 0, 1), Port: 1053})
		if err != nil {
			log.Fatal(err)
		}
		defer c.Close()
		clients = append(clients, c)
	}
	var upstream *atomic.Uint64
	if len(os.Args) == 6 {
		upstream = origin(os.Args[4], os.Args[5])
	}
	if !query(clients[0], 1, "adsrvr.org", 0) {
		log.Fatal("real filter probe failed")
	}
	fmt.Println("adsrvr.org blocked by loaded lists")
	p := "/proc/" + pid + "/status"
	hz, _ := strconv.ParseFloat(os.Args[3], 64)
	if hz <= 0 {
		log.Fatal("invalid CLK_TCK")
	}
	for _, rate := range []int{10, 50, 100} {
		var samples []int64
		start := time.Now()
		u := ticks(pid)
		bad := 0
		minRAM := value("/proc/meminfo", "MemAvailable:")
		for i := 0; i < rate*10; i++ {
			if i%rate == 0 {
				free := value("/proc/meminfo", "MemAvailable:")
				if free < minRAM {
					minRAM = free
				}
				if free < 245760 || value(p, "VmRSS:") > 204800 {
					log.Fatal("RAM guard")
				}
			}
			due := start.Add(time.Duration(i) * time.Second / time.Duration(rate))
			if time.Since(due) > time.Second {
				log.Fatal("load too high")
			}
			time.Sleep(time.Until(due))
			name := fmt.Sprintf("q%d-%d.ucg-allow.test", rate, i)
			want := uint32(0xc000027b)
			if upstream != nil {
				name = fmt.Sprintf("q%d-%d.ucg-origin.test", rate, i)
			}
			if i%5 == 0 {
				name = fmt.Sprintf("q%d-%d.adsrvr.org", rate, i)
				want = 0
			}
			t := time.Now()
			if !query(clients[i%len(clients)], i+2, name, want) {
				bad++
				if bad > 3 {
					log.Fatal("too many invalid DNS replies")
				}
			}
			samples = append(samples, time.Since(t).Microseconds())
		}
		elapsed := time.Since(start).Seconds()
		cpu := 100 * float64(ticks(pid)-u) / hz / elapsed
		sort.Slice(samples, func(i, j int) bool { return samples[i] < samples[j] })
		fmt.Printf("QPS=%d n=%d errors=%d p95_us=%d CPU_core=%.1f%%\n", rate, len(samples), bad, samples[(len(samples)*95-1)/100], cpu)
		fmt.Printf("RSS_KiB=%d peak_KiB=%d min_available_KiB=%d\n", value(p, "VmRSS:"), value(p, "VmHWM:"), minRAM)
		if bad != 0 {
			log.Fatal("invalid replies")
		}
	}
	if upstream != nil {
		fmt.Printf("A via HTTPS origin=%d\n", upstream.Load())
		if upstream.Load() < 1280 {
			log.Fatal("upstream path incomplete")
		}
	}
}
func main() {
	if len(os.Args) == 6 && os.Args[1] == "panel" {
		panel(os.Args[2], os.Args[3], os.Args[4], os.Args[5])
		return
	}
	if (len(os.Args) == 4 || len(os.Args) == 6) && os.Args[1] == "bench" {
		bench(os.Args[2])
		return
	}
	log.Fatal("usage: panel ADDRESS CIDR CERT KEY | bench PID CLK_TCK")
}
