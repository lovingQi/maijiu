import { useEffect, useState } from 'react'
import { Card, Input, Button, Space, Popconfirm, message } from 'antd'
import { api } from '../api.js'
import ResponsiveTable from '../components/ResponsiveTable.jsx'
import useIsMobile from '../hooks/useIsMobile.js'

export default function SensitiveWordPage() {
  const isMobile = useIsMobile()
  const [data, setData] = useState([])
  const [loading, setLoading] = useState(false)
  const [word, setWord] = useState('')

  const load = async () => {
    setLoading(true)
    try {
      const r = await api.listSensitiveWords()
      setData(r.items)
    } catch (e) {
      message.error('加载失败：' + e.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [])

  const add = async () => {
    const w = word.trim()
    if (!w) return
    try {
      await api.addSensitiveWord(w)
      message.success('已添加')
      setWord('')
      load()
    } catch (e) {
      message.error('添加失败：' + e.message)
    }
  }

  const remove = async (id) => {
    try {
      await api.deleteSensitiveWord(id)
      message.success('已删除')
      load()
    } catch (e) {
      message.error('删除失败：' + e.message)
    }
  }

  const columns = [
    { title: 'ID', dataIndex: 'id', width: 64 },
    { title: '敏感词', dataIndex: 'word' },
    { title: '添加人', dataIndex: 'created_by', width: 120, render: (v) => v || '-' },
    {
      title: '添加时间',
      dataIndex: 'created_at',
      width: 180,
      render: (t) => (t ? new Date(t).toLocaleString() : '-'),
    },
    {
      title: '操作',
      width: 90,
      render: (_, row) => (
        <Popconfirm title="确认删除？" onConfirm={() => remove(row.id)}>
          <Button size="small" type="link" danger>
            删除
          </Button>
        </Popconfirm>
      ),
    },
  ]

  return (
    <Card
      title="敏感词维护"
      extra={
        <Space>
          <Input
            placeholder="输入敏感词"
            value={word}
            onChange={(e) => setWord(e.target.value)}
            onPressEnter={add}
            style={{ width: isMobile ? '100%' : 200 }}
          />
          <Button type="primary" onClick={add}>
            添加
          </Button>
          <Button onClick={load}>刷新</Button>
        </Space>
      }
    >
      <ResponsiveTable rowKey="id" loading={loading} dataSource={data} columns={columns} size="small" />
    </Card>
  )
}
