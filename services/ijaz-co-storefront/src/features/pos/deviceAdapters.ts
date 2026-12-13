export function printReceipt(): void {
  if (typeof window !== 'undefined') window.print();
}

export interface BrowserSerialPort {
  readable: ReadableStream<Uint8Array> | null;
  writable: WritableStream<Uint8Array> | null;
  open(options: { baudRate: number }): Promise<void>;
  close(): Promise<void>;
}

interface WebSerialApi {
  requestPort(): Promise<BrowserSerialPort>;
}

async function requestSerialPort(baudRate: number): Promise<BrowserSerialPort> {
  const serial = (navigator as Navigator & { serial?: WebSerialApi }).serial;
  if (!serial) throw new Error('Web Serial is not available. Use a supported desktop browser over HTTPS.');
  const port = await serial.requestPort();
  await port.open({ baudRate });
  return port;
}

export async function connectScale(baudRate = 9600): Promise<BrowserSerialPort> {
  return requestSerialPort(baudRate);
}

export async function connectReceiptPrinter(baudRate = 9600): Promise<BrowserSerialPort> {
  const port = await requestSerialPort(baudRate);
  if (!port.writable) {
    await port.close();
    throw new Error('The selected printer did not open a writable serial stream.');
  }
  return port;
}

export function readScaleValues(port: BrowserSerialPort, onValue: (quantity: number) => void, onError: (message: string) => void): () => Promise<void> {
  if (!port.readable) throw new Error('The selected scale did not open a readable serial stream.');
  const reader = port.readable.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  let stopped = false;

  const reading = (async () => {
    try {
      while (!stopped) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split(/\r?\n/);
        buffer = lines.pop() ?? '';
        for (const line of lines) {
          const parsed = Number(line.trim());
          if (line.trim() && Number.isFinite(parsed) && parsed > 0) onValue(parsed);
        }
      }
    } catch (error) {
      if (!stopped) onError(error instanceof Error ? error.message : 'Scale connection was interrupted.');
    } finally {
      reader.releaseLock();
    }
  })();

  return async () => {
    stopped = true;
    await reader.cancel().catch(() => undefined);
    await reading;
    await port.close().catch(() => undefined);
  };
}

export async function printEscPosReceipt(port: BrowserSerialPort, receipt: {
  receipt: string;
  customer: string;
  items: Array<{ name: string; quantity: number; unit: string; total: number }>;
  total: number;
  payment: string;
  cashReceived?: number;
  change?: number;
  issuedAt?: string;
  reference?: string;
}): Promise<void> {
  if (!port.writable) throw new Error('The receipt printer is not ready to receive data.');
  const safeLine = (value: string) => value.replace(/[^\x20-\x7e]/g, ' ').slice(0, 32);
  const content = [
    '\x1b@',
    '\x1ba\x01',
    'IJAZ & CO',
    'LAHORE MAIN BRANCH',
    '\x1ba\x00',
    '--------------------------------',
    `Receipt: ${safeLine(receipt.receipt)}`,
    `Customer: ${safeLine(receipt.customer)}`,
    ...(receipt.issuedAt ? [`Date: ${safeLine(receipt.issuedAt)}`] : []),
    ...receipt.items.map((item) => `${safeLine(item.name)} ${item.quantity.toFixed(4)} ${safeLine(item.unit)} PKR ${item.total.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`),
    `Total: PKR ${receipt.total.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`,
    `Payment: ${safeLine(receipt.payment)}`,
    ...(receipt.reference ? [`Reference: ${safeLine(receipt.reference)}`] : []),
    ...(receipt.cashReceived !== undefined ? [`Cash received: PKR ${receipt.cashReceived.toFixed(2)}`, `Change: PKR ${(receipt.change ?? 0).toFixed(2)}`] : []),
    '--------------------------------',
    'Thank you for your business',
    '\n\n\n\x1dV\x00'
  ].join('\n');
  const writer = port.writable.getWriter();
  try {
    await writer.write(new TextEncoder().encode(content));
  } finally {
    writer.releaseLock();
  }
}
